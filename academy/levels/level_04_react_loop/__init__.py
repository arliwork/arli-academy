"""
Level 4: Hermes ReAct Planning Loop

The outer iteration loop — the core architectural foundation of every
modern harness. Code observe → think → act → reflect cycle.

From "What is an Agent Harness" (Aparna, Arize):
"The while loop is the core foundation of the Harness 1.0 architecture."
"""

from ..base import BaseLevel, TestResult


class Level04ReActLoop(BaseLevel):
    number = 4
    name = "Hermes ReAct Planning Loop"
    description = (
        "Code observe → think → act → reflect cycle, set iteration limits, "
        "add self-critique prompts, prevent infinite loops."
    )
    required_levels = [1, 2]

    def spec(self) -> str:
        return """
# Level 4: Hermes ReAct Planning Loop

## What You Must Build

The outer iteration loop — the engine that drives tool-calling until the task is done.

### Requirements

1. **ReActLoop class** that implements the core while loop:
   - `run(task: str) -> LoopResult` — execute until done or max iterations
   - State machine: THINK → ACT → OBSERVE → REFLECT → (repeat or STOP)
   - Max iterations configurable (default: 25)
   - Tracks: iteration count, tool calls made, tokens used, elapsed time

2. **LoopResult dataclass** with:
   - `success: bool`
   - `final_answer: str`
   - `iterations: int`
   - `tool_calls: list[ToolCallRecord]`
   - `total_tokens: int`
   - `elapsed_seconds: float`
   - `stop_reason: str`  # "task_complete", "max_iterations", "error", "interrupted"

3. **Infinite loop prevention**:
   - Hard cap on iterations (configurable, default 25)
   - Idempotency detection: if 3 consecutive tool calls produce identical results → warn, on 5th → force stop
   - Same-tool-failure detection: if same tool fails 3 times → abort with error
   - No-progress detection: if token count hasn't meaningfully changed in 2 iterations → prompt model to rethink

4. **Self-critique mechanism**:
   - Every N iterations (configurable, default 5): inject a reflection prompt
   - Reflection prompt asks: "Are you making progress? What have you learned? What should you do differently?"
   - Model's reflection is stored in loop trace but not counted as a tool call

5. **Steering support**:
   - `interrupt()` — sets a flag, next iteration checks and stops gracefully
   - `inject(message: str)` — inserts a user message into the next LLM call
   - Loop checks for interrupts before each model call

6. **Observability**:
   - `trace() -> list[LoopStep]` — full execution trace
   - Each step records: step_number, state, action, observation, tokens_used, timestamp
   - Trace survives loop completion/failure

### API Contract

```python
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
    state: str  # "think", "act", "observe", "reflect"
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

class ReActLoop:
    def __init__(self, agent, max_iterations: int = 25,
                 reflection_interval: int = 5,
                 idempotency_warn_limit: int = 3,
                 idempotency_stop_limit: int = 5,
                 same_tool_fail_limit: int = 3): ...
    def run(self, task: str) -> LoopResult: ...
    def interrupt(self) -> None: ...
    def inject(self, message: str) -> None: ...
    def trace(self) -> list[LoopStep]: ...
```
"""

    def reference_implementation(self) -> str:
        return "academy/levels/level_04_react_loop/reference.py"

    def evaluate(self, trainee_module) -> list[TestResult]:
        results: list[TestResult] = []
        ReActLoop = getattr(trainee_module, "ReActLoop", None)
        LoopResult = getattr(trainee_module, "LoopResult", None)
        LoopStep = getattr(trainee_module, "LoopStep", None)

        if ReActLoop is None:
            results.append(TestResult(name="class_exists", passed=False, score=0.0,
                          message="ReActLoop class not found."))
            return results
        results.append(TestResult(name="class_exists", passed=True, score=1.0,
                       message="ReActLoop class found."))

        if LoopResult is None:
            results.append(TestResult(name="loopresult_dataclass", passed=False, score=0.0,
                          message="LoopResult not found."))
        else:
            results.append(TestResult(name="loopresult_dataclass", passed=True, score=1.0,
                           message="LoopResult found."))

        # Create a mock agent that returns a final answer after 2 tool calls
        class MockAgent:
            def __init__(self):
                self.call_count = 0
                self.responses = [
                    '{"tool": "search", "args": {"query": "test"}}',
                    '{"tool": "read", "args": {"path": "/tmp/x"}}',
                    "STOP: Task complete. The answer is 42.",
                ]
            def run(self, prompt):
                resp = self.responses[min(self.call_count, len(self.responses)-1)]
                self.call_count += 1
                return resp

        class MockToolExecutor:
            def execute(self, name, args):
                results = {"search": "Found 3 results", "read": "File contents: answer=42"}
                return results.get(name, "ok")

        try:
            loop = ReActLoop(MockAgent(), max_iterations=10, reflection_interval=10)
            loop.tool_executor = MockToolExecutor()
            result = loop.run("Find the answer")

            # Check result structure
            has_fields = all(hasattr(result, f) for f in
                           ["success", "final_answer", "iterations", "tool_calls",
                            "total_tokens", "elapsed_seconds", "stop_reason"])
            results.append(TestResult(
                name="loopresult_fields", passed=has_fields, score=1.0 if has_fields else 0.0,
                message="LoopResult has all required fields." if has_fields
                else "LoopResult missing fields.",
            ))

            results.append(TestResult(
                name="loop_completes", passed=result.success, score=1.0 if result.success else 0.0,
                message=f"Loop completed: {result.stop_reason}" if result.success
                else "Loop did not complete successfully.",
            ))

            results.append(TestResult(
                name="iterations_tracked", passed=result.iterations > 0, score=1.0,
                message=f"Tracked {result.iterations} iterations.",
            ))

        except Exception as e:
            results.append(TestResult(name="loop_execution", passed=False, score=0.0,
                          message=f"Loop crashed: {e}"))

        # Test interrupt
        try:
            loop2 = ReActLoop(MockAgent(), max_iterations=100, reflection_interval=100)
            loop2.tool_executor = MockToolExecutor()
            loop2.interrupt()
            result2 = loop2.run("test")
            interrupted = result2.stop_reason == "interrupted"
            results.append(TestResult(
                name="interrupt_works", passed=interrupted, score=1.0 if interrupted else 0.0,
                message=f"Interrupt stopped loop: {result2.stop_reason}" if interrupted
                else f"Interrupt didn't stop: {result2.stop_reason}",
            ))
        except Exception as e:
            results.append(TestResult(name="interrupt_works", passed=False, score=0.0,
                          message=f"Interrupt test crashed: {e}"))

        # Test trace
        try:
            loop3 = ReActLoop(MockAgent(), max_iterations=10)
            loop3.tool_executor = MockToolExecutor()
            loop3.run("test")
            trace = loop3.trace()
            has_trace = isinstance(trace, list) and len(trace) > 0
            results.append(TestResult(
                name="trace_recording", passed=has_trace, score=1.0 if has_trace else 0.0,
                message=f"Trace has {len(trace)} steps." if has_trace else "No trace recorded.",
            ))
        except Exception as e:
            results.append(TestResult(name="trace_recording", passed=False, score=0.0,
                          message=f"Trace test crashed: {e}"))

        # Test max_iterations stop
        try:
            loop4 = ReActLoop(MockAgent(), max_iterations=2, reflection_interval=100)
            loop4.tool_executor = MockToolExecutor()
            result4 = loop4.run("test")
            maxed_out = result4.stop_reason == "max_iterations"
            results.append(TestResult(
                name="max_iterations_stop", passed=maxed_out, score=1.0 if maxed_out else 0.0,
                message=f"Stopped at max: {result4.stop_reason}" if maxed_out
                else f"Expected max_iterations, got: {result4.stop_reason}",
            ))
        except Exception as e:
            results.append(TestResult(name="max_iterations_stop", passed=False, score=0.0,
                          message=f"Max iterations test crashed: {e}"))

        return results

    def rubric(self) -> dict[str, float]:
        return {
            "class_exists": 0.05, "loopresult_dataclass": 0.10,
            "loopresult_fields": 0.15, "loop_completes": 0.15,
            "iterations_tracked": 0.10, "interrupt_works": 0.15,
            "trace_recording": 0.15, "max_iterations_stop": 0.15,
        }
