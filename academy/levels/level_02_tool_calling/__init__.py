"""
Level 2: Hermes Tool-Calling Implementation

Define JSON schemas for tools, parse Hermes structured outputs,
execute functions, handle parsing errors gracefully.
"""

from ..base import BaseLevel, TestResult


class Level02ToolCalling(BaseLevel):
    number = 2
    name = "Hermes Tool-Calling Implementation"
    description = "Define JSON schemas for tools, parse structured outputs, execute functions, handle parsing errors gracefully."
    required_levels = [1]

    def spec(self) -> str:
        return """
# Level 2: Hermes Tool-Calling Implementation

## What You Must Build

A tool-calling system that allows Hermes to execute functions based on structured JSON output.

### Requirements

1. **ToolRegistry class** that:
   - Registers tools with JSON Schema definitions
   - Validates tool schemas (must have name, description, parameters)
   - Exposes tools as OpenAI-compatible function definitions

2. **ToolExecutor class** that:
   - Accepts a tool name and arguments dict
   - Looks up the tool function
   - Calls it with parsed arguments
   - Returns the result

3. **HermesToolCallParser** that:
   - Parses LLM response for tool call (JSON block in text)
   - Extracts tool name and arguments
   - Handles malformed JSON gracefully (retry hints)
   - Supports both `{"tool": "name", "args": {...}}` and OpenAI `tool_calls` format

4. **HermesAgent class** (combines ChatSession + tools):
   - Inherits or wraps ChatSession from Level 1
   - Has a `run(prompt)` method that:
     - Sends prompt to LLM
     - If LLM returns a tool call → executes tool → feeds result back to LLM
     - Returns final response
   - Configurable max tool iterations (default 5)

5. **Error handling**:
   - Tool not found → `ToolNotFoundError`
   - Schema validation failure → `SchemaValidationError`
   - Execution failure → return error as tool result (don't crash)
   - Malformed JSON → `ParseError` with raw text for debugging

### Built-in Tools (minimum)

```python
# These must be pre-registered for the test suite:
{
    "name": "get_current_time",
    "description": "Get the current time",
    "parameters": {"type": "object", "properties": {}, "required": []}
}
{
    "name": "calculate",
    "description": "Evaluate a mathematical expression",
    "parameters": {
        "type": "object",
        "properties": {
            "expression": {"type": "string", "description": "Math expression to evaluate"}
        },
        "required": ["expression"]
    }
}
```
"""

    def reference_implementation(self) -> str:
        return "academy/levels/level_02_tool_calling/reference.py"

    def evaluate(self, trainee_module) -> list[TestResult]:
        results: list[TestResult] = []

        # Check all required classes exist
        required = ["ToolRegistry", "ToolExecutor", "HermesToolCallParser"]
        for cls_name in required:
            if not hasattr(trainee_module, cls_name):
                results.append(TestResult(
                    name=f"class_{cls_name.lower()}",
                    passed=False,
                    score=0.0,
                    message=f"Class {cls_name} not found.",
                ))
        if any(not r.passed for r in results):
            return results

        ToolRegistry = trainee_module.ToolRegistry
        ToolExecutor = trainee_module.ToolExecutor
        HermesToolCallParser = trainee_module.HermesToolCallParser

        results.append(TestResult(
            name="all_classes_exist",
            passed=True,
            score=1.0,
            message="All required classes found.",
        ))

        # Test: Register a tool
        registry = ToolRegistry()
        try:
            registry.register(
                name="get_current_time",
                description="Get the current time",
                parameters={"type": "object", "properties": {}, "required": []},
                fn=lambda: "2026-06-17T12:00:00Z",
            )
            results.append(TestResult(
                name="tool_registration",
                passed=True,
                score=1.0,
                message="Tool registered successfully.",
            ))
        except Exception as e:
            results.append(TestResult(
                name="tool_registration",
                passed=False,
                score=0.0,
                message=f"Tool registration failed: {e}",
            ))
            return results

        # Test: List tools as OpenAI format
        tools = registry.to_openai_format()
        has_format = (
            isinstance(tools, list)
            and len(tools) > 0
            and "function" in tools[0]
        )
        results.append(TestResult(
            name="openai_format",
            passed=has_format,
            score=1.0 if has_format else 0.0,
            message="OpenAI function format correct." if has_format
            else "to_openai_format() returned unexpected format.",
        ))

        # Test: Register calculate tool
        registry.register(
            name="calculate",
            description="Evaluate a math expression",
            parameters={
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "Math expression"}
                },
                "required": ["expression"],
            },
            fn=lambda expression: str(eval(expression)),
        )

        # Test: Execute a tool
        executor = ToolExecutor(registry)
        try:
            result = executor.execute("calculate", {"expression": "2 + 2"})
            results.append(TestResult(
                name="tool_execution",
                passed=result == "4" or result == 4,
                score=1.0,
                message=f"Tool executed successfully: 2+2={result}",
            ))
        except Exception as e:
            results.append(TestResult(
                name="tool_execution",
                passed=False,
                score=0.0,
                message=f"Tool execution failed: {e}",
            ))

        # Test: Tool not found error
        try:
            executor.execute("nonexistent_tool", {})
            results.append(TestResult(
                name="tool_not_found_error",
                passed=False,
                score=0.0,
                message="No error raised for nonexistent tool.",
            ))
        except Exception as e:
            has_custom = "ToolNotFound" in type(e).__name__
            results.append(TestResult(
                name="tool_not_found_error",
                passed=has_custom,
                score=1.0 if has_custom else 0.5,
                message=f"Error raised: {type(e).__name__}" if has_custom
                else f"Error raised but not ToolNotFoundError: {type(e).__name__}",
            ))

        # Test: Parse tool call from text
        parser = HermesToolCallParser()
        test_input = '{"tool": "calculate", "args": {"expression": "3 * 4"}}'
        try:
            tool_name, tool_args = parser.parse(test_input)
            parsed_ok = tool_name == "calculate" and tool_args == {"expression": "3 * 4"}
            results.append(TestResult(
                name="parse_json_tool_call",
                passed=parsed_ok,
                score=1.0 if parsed_ok else 0.0,
                message=f"Parsed: tool={tool_name}, args={tool_args}" if parsed_ok
                else f"Expected calculate/{{expression: '3*4'}}, got {tool_name}/{tool_args}",
            ))
        except Exception as e:
            results.append(TestResult(
                name="parse_json_tool_call",
                passed=False,
                score=0.0,
                message=f"Parse failed: {e}",
            ))

        # Test: Parse OpenAI tool_calls format
        openai_input = {
            "tool_calls": [{
                "function": {"name": "calculate", "arguments": '{"expression": "10/2"}'}
            }]
        }
        try:
            tool_name, tool_args = parser.parse(openai_input)
            parsed_ok = tool_name == "calculate"
            results.append(TestResult(
                name="parse_openai_tool_calls",
                passed=parsed_ok,
                score=1.0 if parsed_ok else 0.0,
                message=f"OpenAI format parsed: {tool_name}" if parsed_ok
                else f"Failed to parse OpenAI format: {tool_name}",
            ))
        except Exception as e:
            results.append(TestResult(
                name="parse_openai_tool_calls",
                passed=False,
                score=0.0,
                message=f"OpenAI format parse failed: {e}",
            ))

        # Test: Parse malformed JSON
        bad_json = '{"tool": "calc", args: broken}'
        try:
            parser.parse(bad_json)
            results.append(TestResult(
                name="parse_malformed_json",
                passed=False,
                score=0.0,
                message="No error for malformed JSON.",
            ))
        except Exception as e:
            is_parse_error = "Parse" in type(e).__name__ or "JSON" in str(e).upper()
            results.append(TestResult(
                name="parse_malformed_json",
                passed=is_parse_error,
                score=1.0 if is_parse_error else 0.3,
                message=f"Malformed JSON handled: {type(e).__name__}",
            ))

        # Test: HermesAgent class exists with run method
        HermesAgent = getattr(trainee_module, "HermesAgent", None)
        if HermesAgent is not None:
            has_run = hasattr(HermesAgent, "run") and callable(getattr(HermesAgent, "run"))
            results.append(TestResult(
                name="agent_run_method",
                passed=has_run,
                score=1.0 if has_run else 0.0,
                message="HermesAgent.run() exists." if has_run
                else "HermesAgent missing run() method.",
            ))
        else:
            results.append(TestResult(
                name="agent_run_method",
                passed=False,
                score=0.0,
                message="HermesAgent class not found.",
            ))

        return results

    def rubric(self) -> dict[str, float]:
        return {
            "all_classes_exist": 0.10,
            "tool_registration": 0.15,
            "openai_format": 0.10,
            "tool_execution": 0.15,
            "tool_not_found_error": 0.10,
            "parse_json_tool_call": 0.15,
            "parse_openai_tool_calls": 0.10,
            "parse_malformed_json": 0.10,
            "agent_run_method": 0.05,
        }
