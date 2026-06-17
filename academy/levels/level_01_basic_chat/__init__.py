"""
Level 1: Hermes Basic Chat Interface

Build a clean UI wrapping Hermes model:
- Handle system/user roles
- Stream responses
- Manage session state
"""

from ..base import BaseLevel, TestResult


class Level01BasicChat(BaseLevel):
    number = 1
    name = "Hermes Basic Chat Interface"
    description = "Build a clean UI wrapping Hermes model, handle system/user roles, stream responses, manage session state."
    required_levels = []

    def spec(self) -> str:
        return """
# Level 1: Hermes Basic Chat Interface

## What You Must Build

A Python module that provides a chat interface for a Hermes-compatible LLM.

### Requirements

1. **ChatSession class** that:
   - Accepts a `system_prompt` at initialization
   - Maintains message history (system, user, assistant roles)
   - Has an `add_message(role, content)` method
   - Exposes `messages` property returning the full history

2. **send_message(content) method** that:
   - Adds user message to history
   - Calls the LLM API (configurable endpoint)
   - Returns the full assistant response text
   - Adds assistant response to history

3. **send_message_stream(content) method** that:
   - Same as above but yields tokens as they arrive (generator)
   - Must handle SSE streaming protocol

4. **Session persistence**:
   - `save(path)` — serialize session to JSON
   - `load(path)` — restore session from JSON (classmethod)

5. **Error handling**:
   - API connection failures → raise `ConnectionError` with meaningful message
   - Invalid role → raise `ValueError`
   - Empty content → raise `ValueError`
   - HTTP errors → raise `APIError` with status code

### API Contract

```python
class ChatSession:
    def __init__(self, system_prompt: str = "", api_base: str = "", api_key: str = ""): ...
    def add_message(self, role: str, content: str) -> None: ...
    def send_message(self, content: str) -> str: ...
    def send_message_stream(self, content: str) -> Generator[str, None, None]: ...
    def save(self, path: str) -> None: ...
    @classmethod
    def load(cls, path: str) -> ChatSession: ...
    @property
    def messages(self) -> list[dict]: ...
```

### Constraints
- No external LLM client libraries (use `httpx` or `requests` directly)
- Must handle both OpenAI-compatible and custom endpoints
- Responses must be parseable from JSON: `response["choices"][0]["message"]["content"]`
"""

    def reference_implementation(self) -> str:
        return "academy/levels/level_01_basic_chat/reference.py"

    def evaluate(self, trainee_module) -> list[TestResult]:
        """Run all tests against trainee implementation."""
        results: list[TestResult] = []
        ChatSession = getattr(trainee_module, "ChatSession", None)

        if ChatSession is None:
            results.append(TestResult(
                name="class_exists",
                passed=False,
                score=0.0,
                message="ChatSession class not found in trainee module.",
            ))
            # Skip remaining tests — can't test without the class
            return results

        results.append(TestResult(
            name="class_exists",
            passed=True,
            score=1.0,
            message="ChatSession class found.",
        ))

        # Test 1: Initialization
        session = None
        try:
            session = ChatSession(system_prompt="You are a helpful assistant.")
            results.append(TestResult(
                name="initialization",
                passed=True,
                score=1.0,
                message="ChatSession initialized successfully.",
            ))
        except Exception as e:
            results.append(TestResult(
                name="initialization",
                passed=False,
                score=0.0,
                message=f"Failed to initialize: {e}",
            ))
            return results

        # Test 2: System prompt in messages
        msgs = session.messages
        has_system = any(m["role"] == "system" for m in msgs)
        results.append(TestResult(
            name="system_prompt_stored",
            passed=has_system,
            score=1.0 if has_system else 0.0,
            message="System prompt stored in messages." if has_system
            else "System prompt not found in messages.",
        ))

        # Test 3: add_message with valid roles
        valid_roles = True
        for role in ["user", "assistant"]:
            try:
                session.add_message(role, f"Test {role} message")
            except Exception:
                valid_roles = False
        results.append(TestResult(
            name="add_message_valid_roles",
            passed=valid_roles,
            score=1.0 if valid_roles else 0.0,
            message="Valid roles accepted." if valid_roles
            else "add_message failed for valid roles.",
        ))

        # Test 4: add_message rejects invalid role
        invalid_blocked = False
        try:
            session.add_message("invalid_role", "test")
        except ValueError:
            invalid_blocked = True
        except Exception:
            pass
        results.append(TestResult(
            name="add_message_invalid_role",
            passed=invalid_blocked,
            score=1.0 if invalid_blocked else 0.0,
            message="Invalid role rejected with ValueError." if invalid_blocked
            else "Invalid role was not rejected.",
        ))

        # Test 5: add_message rejects empty content
        empty_blocked = False
        try:
            session.add_message("user", "")
        except ValueError:
            empty_blocked = True
        except Exception:
            pass
        results.append(TestResult(
            name="add_message_empty_content",
            passed=empty_blocked,
            score=1.0 if empty_blocked else 0.0,
            message="Empty content rejected." if empty_blocked
            else "Empty content was not rejected.",
        ))

        # Test 6: Message history integrity
        session2 = ChatSession(system_prompt="You are helpful.")
        session2.add_message("user", "Hello")
        session2.add_message("assistant", "Hi there!")
        msgs = session2.messages
        expected_sequence = ["system", "user", "assistant"]
        actual_sequence = [m["role"] for m in msgs]
        history_ok = actual_sequence == expected_sequence
        results.append(TestResult(
            name="message_history_integrity",
            passed=history_ok,
            score=1.0 if history_ok else 0.5,
            message=f"Message history correct: {actual_sequence}" if history_ok
            else f"Expected {expected_sequence}, got {actual_sequence}",
        ))

        # Test 7: Save/Load roundtrip
        import tempfile, os
        tmp = tempfile.mktemp(suffix=".json")
        try:
            session2.save(tmp)
            loaded = ChatSession.load(tmp)
            loaded_msgs = loaded.messages
            roundtrip_ok = (
                len(loaded_msgs) == 3 and
                loaded_msgs[0]["role"] == "system" and
                loaded_msgs[1]["role"] == "user" and
                loaded_msgs[1]["content"] == "Hello"
            )
            results.append(TestResult(
                name="save_load_roundtrip",
                passed=roundtrip_ok,
                score=1.0 if roundtrip_ok else 0.0,
                message="Save/load roundtrip successful." if roundtrip_ok
                else "Save/load produced incorrect data.",
            ))
        except Exception as e:
            results.append(TestResult(
                name="save_load_roundtrip",
                passed=False,
                score=0.0,
                message=f"Save/load failed: {e}",
            ))
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

        # Test 8: send_message_stream is a generator
        session3 = ChatSession(system_prompt="test")
        has_stream = hasattr(session3, "send_message_stream")
        if has_stream:
            import inspect
            is_gen = inspect.isgeneratorfunction(session3.send_message_stream)
            results.append(TestResult(
                name="stream_method_exists",
                passed=is_gen,
                score=1.0 if is_gen else 0.5,
                message="send_message_stream is a generator function." if is_gen
                else "send_message_stream exists but is not a generator.",
            ))
        else:
            results.append(TestResult(
                name="stream_method_exists",
                passed=False,
                score=0.0,
                message="send_message_stream method not found.",
            ))

        # Test 9: Custom exceptions defined
        exceptions_ok = True
        for exc_name in ["APIError", "ConnectionError"]:
            if not hasattr(trainee_module, exc_name):
                exceptions_ok = False
                break
        results.append(TestResult(
            name="custom_exceptions",
            passed=exceptions_ok,
            score=1.0 if exceptions_ok else 0.0,
            message="APIError and ConnectionError defined." if exceptions_ok
            else "Missing custom exception classes.",
        ))

        return results

    def rubric(self) -> dict[str, float]:
        return {
            "class_exists": 0.05,
            "initialization": 0.10,
            "system_prompt_stored": 0.10,
            "add_message_valid_roles": 0.10,
            "add_message_invalid_role": 0.10,
            "add_message_empty_content": 0.10,
            "message_history_integrity": 0.15,
            "save_load_roundtrip": 0.15,
            "stream_method_exists": 0.10,
            "custom_exceptions": 0.05,
        }
