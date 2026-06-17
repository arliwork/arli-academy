"""
Level 4 — Reference Implementation: ReAct Planning Loop

The outer iteration loop — core of every modern harness.
THINK → ACT → OBSERVE → REFLECT → repeat.

With infinite-loop prevention: idempotency detection, same-tool failure
limits, no-progress detection, and steering support.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCallRecord:
    tool_name: str
    arguments: dict
    result: Any
    success: bool
    tokens_used: int
    timestamp: float


@dataclass
class LoopStep:
    step_number: int
    state: str
    action: str
    observation: str
    tokens_used: int
    timestamp: float


@dataclass
class LoopResult:
    success: bool
    final_answer: str
    iterations: int
    tool_calls: list[ToolCallRecord]
    total_tokens: int
    elapsed_seconds: float
    stop_reason: str


SELF_CRITIQUE_PROMPT = """
[SYSTEM REFLECTION — Iteration {iteration}]
Pause and reflect:
1. Are you making progress toward the goal?
2. What have you learned so far?
3. What should you do differently?
4. Is there a simpler approach?
Continue working after this reflection.
"""


class ReActLoop:
    """The core outer iteration loop: THINK → ACT → OBSERVE → REFLECT."""

    def __init__(
        self,
        agent,                          # HermesAgent from Level 2
        tool_executor=None,
        max_iterations: int = 25,
        reflection_interval: int = 5,
        idempotency_warn_limit: int = 3,
        idempotency_stop_limit: int = 5,
        same_tool_fail_limit: int = 3,
    ):
        self.agent = agent
        self.tool_executor = tool_executor
        self.max_iterations = max_iterations
        self.reflection_interval = reflection_interval
        self.idempotency_warn_limit = idempotency_warn_limit
        self.idempotency_stop_limit = idempotency_stop_limit
        self.same_tool_fail_limit = same_tool_fail_limit

        self._interrupted = False
        self._injected_messages: list[str] = []
        self._trace: list[LoopStep] = []
        self._tool_calls: list[ToolCallRecord] = []
        self._total_tokens = 0

        # Infinite-loop prevention state
        self._consecutive_identical: dict[str, int] = {}
        self._same_tool_failures: dict[str, int] = {}
        self._last_token_count = 0
        self._no_progress_count = 0

    def run(self, task: str) -> LoopResult:
        """Execute the ReAct loop until completion or limit."""
        start_time = time.monotonic()
        iteration = 0
        final_answer = ""
        stop_reason = "task_complete"

        current_prompt = task

        while iteration < self.max_iterations:
            # Check for interrupt
            if self._interrupted:
                stop_reason = "interrupted"
                break

            # Inject any external messages
            if self._injected_messages:
                current_prompt += "\n\n[EXTERNAL MESSAGE] " + self._injected_messages.pop(0)

            iteration += 1
            step_start = time.monotonic()

            # ── THINK ──────────────────────────────────────
            self._trace.append(LoopStep(
                step_number=iteration, state="think",
                action="model_call", observation="",
                tokens_used=self._total_tokens,
                timestamp=step_start,
            ))

            # Inject reflection prompt periodically
            if iteration > 1 and iteration % self.reflection_interval == 0:
                reflect_prompt = SELF_CRITIQUE_PROMPT.format(iteration=iteration)
                current_prompt += "\n\n" + reflect_prompt

            # Call the agent
            response = self.agent.run(current_prompt)
            approx_tokens = len(response) // 4 + len(current_prompt) // 4
            self._total_tokens += approx_tokens

            # Check for final answer markers
            if response.strip().upper().startswith("STOP:") or \
               response.strip().upper().startswith("FINAL ANSWER:"):
                final_answer = response
                stop_reason = "task_complete"
                break

            # ── ACT: Parse tool call ───────────────────────
            tool_name = None
            tool_args = {}
            try:
                import json
                # Try full JSON parse first (handles nested objects)
                data = json.loads(response)
                tool_name = data.get("tool", "")
                tool_args = data.get("args", {})
            except json.JSONDecodeError:
                # Fallback: regex for simple tool calls
                import re
                match = re.search(r'\{"tool"\s*:\s*"([^"]+)"\s*,\s*"args"\s*:\s*(\{[^}]+\})', response)
                if match:
                    try:
                        tool_name = match.group(1)
                        tool_args = json.loads(match.group(2))
                    except Exception:
                        pass

            if not tool_name:
                # No tool call — model gave a direct answer
                final_answer = response
                stop_reason = "task_complete"
                break

            self._trace.append(LoopStep(
                step_number=iteration, state="act",
                action=f"tool:{tool_name}", observation=str(tool_args),
                tokens_used=self._total_tokens,
                timestamp=time.monotonic(),
            ))

            # ── OBSERVE: Execute tool ──────────────────────
            tool_result = None
            tool_success = True
            try:
                if self.tool_executor:
                    tool_result = self.tool_executor.execute(tool_name, tool_args)
                else:
                    tool_result = f"[Mock] Executed {tool_name}({tool_args})"
            except Exception as e:
                tool_result = f"Error: {e}"
                tool_success = False

            record = ToolCallRecord(
                tool_name=tool_name, arguments=tool_args,
                result=tool_result, success=tool_success,
                tokens_used=approx_tokens, timestamp=time.monotonic(),
            )
            self._tool_calls.append(record)

            self._trace.append(LoopStep(
                step_number=iteration, state="observe",
                action="tool_result", observation=str(tool_result)[:500],
                tokens_used=self._total_tokens,
                timestamp=time.monotonic(),
            ))

            # ── Infinite-loop prevention ────────────────────
            # Idempotency detection
            result_hash = f"{tool_name}:{str(tool_args)}:{str(tool_result)}"
            self._consecutive_identical[result_hash] = \
                self._consecutive_identical.get(result_hash, 0) + 1

            if self._consecutive_identical[result_hash] >= self.idempotency_stop_limit:
                stop_reason = "idempotency_stop"
                final_answer = f"Stopped: {self.idempotency_stop_limit} consecutive identical tool calls."
                break
            elif self._consecutive_identical[result_hash] >= self.idempotency_warn_limit:
                current_prompt += "\n[WARNING: You've made the same tool call multiple times. Try a different approach.]"

            # Same-tool failure detection
            if not tool_success:
                self._same_tool_failures[tool_name] = \
                    self._same_tool_failures.get(tool_name, 0) + 1
                if self._same_tool_failures[tool_name] >= self.same_tool_fail_limit:
                    stop_reason = "tool_failure_limit"
                    final_answer = f"Tool '{tool_name}' failed {self.same_tool_fail_limit} times. Aborting."
                    break

            # No-progress detection
            if abs(self._total_tokens - self._last_token_count) < 50:
                self._no_progress_count += 1
                if self._no_progress_count >= 2:
                    current_prompt += "\n[HINT: You seem stuck. Try to make concrete progress.]"
                    self._no_progress_count = 0
            else:
                self._no_progress_count = 0
            self._last_token_count = self._total_tokens

            # ── REFLECT: Feed result back ───────────────────
            current_prompt = f"Tool '{tool_name}' returned: {tool_result}"
            self._trace.append(LoopStep(
                step_number=iteration, state="reflect",
                action="feed_result", observation="Result fed back to agent.",
                tokens_used=self._total_tokens,
                timestamp=time.monotonic(),
            ))

        # Max iterations check
        if iteration >= self.max_iterations and stop_reason == "task_complete":
            stop_reason = "max_iterations"
            final_answer = final_answer or "Reached maximum iterations without completion."

        elapsed = time.monotonic() - start_time

        return LoopResult(
            success=stop_reason == "task_complete",
            final_answer=final_answer,
            iterations=iteration,
            tool_calls=list(self._tool_calls),
            total_tokens=self._total_tokens,
            elapsed_seconds=elapsed,
            stop_reason=stop_reason,
        )

    def interrupt(self) -> None:
        """Signal the loop to stop at the next iteration boundary."""
        self._interrupted = True

    def inject(self, message: str) -> None:
        """Inject a message into the next model call."""
        self._injected_messages.append(message)

    def trace(self) -> list[LoopStep]:
        """Return the full execution trace."""
        return list(self._trace)
