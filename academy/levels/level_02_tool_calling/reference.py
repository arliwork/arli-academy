"""
Level 2 — Reference Implementation: Tool-Calling System
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable


# ── Custom Exceptions ──────────────────────────────────────────────

class ToolNotFoundError(Exception):
    """Raised when a requested tool is not in the registry."""
    pass


class SchemaValidationError(Exception):
    """Raised when a tool schema fails validation."""
    pass


class ParseError(Exception):
    """Raised when LLM output cannot be parsed as a tool call."""
    def __init__(self, message: str, raw_text: str = ""):
        self.raw_text = raw_text
        super().__init__(message)


# ── Tool Registry ──────────────────────────────────────────────────

class ToolRegistry:
    """Registry of available tools with JSON Schema definitions."""

    def __init__(self):
        self._tools: dict[str, dict] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: dict,
        fn: Callable,
    ) -> None:
        """Register a tool with its schema and implementation.

        Args:
            name: Unique tool identifier.
            description: Human-readable description.
            parameters: JSON Schema for the tool's arguments.
            fn: The function to call when the tool is invoked.

        Raises:
            SchemaValidationError: If the schema is invalid.
        """
        if not name or not isinstance(name, str):
            raise SchemaValidationError("Tool name is required and must be a string.")
        if not description or not isinstance(description, str):
            raise SchemaValidationError("Tool description is required.")
        if not isinstance(parameters, dict) or "type" not in parameters:
            raise SchemaValidationError(
                "Parameters must be a JSON Schema object with 'type'."
            )

        self._tools[name] = {
            "name": name,
            "description": description,
            "parameters": parameters,
            "fn": fn,
        }

    def get(self, name: str) -> dict:
        """Get a tool by name."""
        if name not in self._tools:
            raise ToolNotFoundError(f"Tool '{name}' not found.")
        return self._tools[name]

    def to_openai_format(self) -> list[dict]:
        """Export tools in OpenAI function-calling format."""
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in self._tools.values()
        ]

    def list_tools(self) -> list[str]:
        """List all registered tool names."""
        return list(self._tools.keys())


# ── Tool Executor ──────────────────────────────────────────────────

class ToolExecutor:
    """Executes tools from a registry by name and arguments."""

    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    def execute(self, tool_name: str, arguments: dict) -> Any:
        """Execute a tool and return its result.

        Args:
            tool_name: Name of the tool to execute.
            arguments: Arguments to pass to the tool function.

        Returns:
            The tool's return value.

        Raises:
            ToolNotFoundError: If the tool is not registered.
        """
        tool = self.registry.get(tool_name)
        try:
            return tool["fn"](**arguments)
        except Exception as e:
            return {"error": str(e), "tool": tool_name}


# ── Tool Call Parser ───────────────────────────────────────────────

class HermesToolCallParser:
    """Parses LLM output to extract tool calls.

    Supports:
    - Hermes format: {"tool": "name", "args": {...}}
    - OpenAI format: {"tool_calls": [{"function": {"name": ..., "arguments": ...}}]}
    - Various edge cases and malformations.
    """

    def parse(self, raw_response: str | dict) -> tuple[str, dict]:
        """Parse an LLM response for a tool call.

        Args:
            raw_response: The raw LLM response (string or dict).

        Returns:
            Tuple of (tool_name, arguments_dict).

        Raises:
            ParseError: If no valid tool call can be extracted.
        """
        # Already a dict
        if isinstance(raw_response, dict):
            return self._parse_dict(raw_response)

        # String — try to find JSON
        if isinstance(raw_response, str):
            return self._parse_string(raw_response)

        raise ParseError(
            f"Unexpected response type: {type(raw_response)}",
            raw_text=str(raw_response),
        )

    def _parse_dict(self, data: dict) -> tuple[str, dict]:
        """Parse tool call from a dict."""
        # OpenAI format: {tool_calls: [{function: {name, arguments}}]}
        if "tool_calls" in data:
            tc = data["tool_calls"]
            if isinstance(tc, list) and len(tc) > 0:
                func = tc[0].get("function", {})
                name = func.get("name", "")
                raw_args = func.get("arguments", "{}")
                if isinstance(raw_args, str):
                    args = json.loads(raw_args)
                else:
                    args = raw_args
                if name:
                    return name, args

        # Hermes format: {tool: "name", args: {...}}
        if "tool" in data:
            return data["tool"], data.get("args", {})

        raise ParseError("Dict does not contain a recognized tool call format.")

    def _parse_string(self, text: str) -> tuple[str, dict]:
        """Parse tool call from a string."""
        # Try to find JSON blocks
        json_match = re.search(r'\{[^{}]*"tool"\s*:\s*"[^"]+"[^{}]*\}', text)
        if json_match:
            try:
                data = json.loads(json_match.group(0))
                return data["tool"], data.get("args", {})
            except json.JSONDecodeError:
                pass

        # Try to parse the whole string as JSON
        try:
            data = json.loads(text)
            return self._parse_dict(data)
        except json.JSONDecodeError:
            pass

        raise ParseError(
            "Could not extract a valid tool call from the response.",
            raw_text=text,
        )


# ── Hermes Agent with Tools ────────────────────────────────────────

class HermesAgent:
    """An agent that combines chat with tool execution.

    Wraps a ChatSession-like object and adds tool-calling capability.
    """

    def __init__(
        self,
        chat_session,          # ChatSession from Level 1
        tool_registry: ToolRegistry,
        max_iterations: int = 5,
    ):
        """Initialize the agent.

        Args:
            chat_session: A ChatSession instance.
            tool_registry: Registry of available tools.
            max_iterations: Maximum tool-calling iterations per run.
        """
        self.session = chat_session
        self.registry = tool_registry
        self.executor = ToolExecutor(tool_registry)
        self.parser = HermesToolCallParser()
        self.max_iterations = max_iterations

    def run(self, prompt: str) -> str:
        """Execute a prompt with tool-calling loop.

        Args:
            prompt: The user's prompt.

        Returns:
            The final assistant response.
        """
        response = self.session.send_message(prompt)

        for _ in range(self.max_iterations):
            try:
                tool_name, tool_args = self.parser.parse(response)
            except ParseError:
                # No tool call — this is the final response
                return response

            # Execute the tool
            try:
                tool_result = self.executor.execute(tool_name, tool_args)
            except ToolNotFoundError:
                tool_result = f"Error: tool '{tool_name}' not found."

            # Feed result back
            result_str = json.dumps(tool_result) if not isinstance(tool_result, str) else tool_result
            response = self.session.send_message(
                f"Tool result for {tool_name}: {result_str}"
            )

        return response
