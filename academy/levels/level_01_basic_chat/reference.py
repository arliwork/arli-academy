"""
Level 1 — Reference Implementation: Hermes Basic Chat Interface

This is the gold-standard implementation that passes all tests.
Trainees should study this AFTER attempting their own implementation.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Generator

import httpx


# ── Custom Exceptions ──────────────────────────────────────────────

class APIError(Exception):
    """Raised when the API returns an HTTP error."""
    def __init__(self, status_code: int, message: str = ""):
        self.status_code = status_code
        super().__init__(f"API error {status_code}: {message}")


class ConnectionError(Exception):
    """Raised when connection to the API fails."""
    pass


# ── ChatSession ────────────────────────────────────────────────────

class ChatSession:
    """A chat session with a Hermes-compatible LLM.

    Manages message history, handles API calls, and supports
    both synchronous and streaming responses.
    """

    VALID_ROLES = {"system", "user", "assistant"}

    def __init__(
        self,
        system_prompt: str = "",
        api_base: str = "https://api.openai.com/v1",
        api_key: str = "",
    ):
        """Initialize a chat session.

        Args:
            system_prompt: The system-level instruction for the model.
            api_base: Base URL for the API endpoint.
            api_key: API key for authentication.
        """
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self._messages: list[dict[str, str]] = []

        if system_prompt:
            self.add_message("system", system_prompt)

    # ── Properties ─────────────────────────────────────────────

    @property
    def messages(self) -> list[dict[str, str]]:
        """Return the full message history (copy)."""
        return list(self._messages)

    # ── Message Management ─────────────────────────────────────

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the history.

        Args:
            role: One of 'system', 'user', 'assistant'.
            content: The message text.

        Raises:
            ValueError: If role is invalid or content is empty.
        """
        if role not in self.VALID_ROLES:
            raise ValueError(
                f"Invalid role '{role}'. Must be one of: {self.VALID_ROLES}"
            )
        if not content or not content.strip():
            raise ValueError("Content must not be empty.")

        self._messages.append({"role": role, "content": content.strip()})

    # ── API Calls ──────────────────────────────────────────────

    def send_message(self, content: str) -> str:
        """Send a user message and return the full assistant response.

        Args:
            content: The user's message text.

        Returns:
            The assistant's complete response text.
        """
        self.add_message("user", content)

        try:
            response = httpx.post(
                f"{self.api_base}/chat/completions",
                json={
                    "model": "hermes",
                    "messages": self._messages,
                    "stream": False,
                },
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=60.0,
            )
        except httpx.ConnectError as e:
            raise ConnectionError(f"Failed to connect to API: {e}")
        except httpx.TimeoutException:
            raise ConnectionError("API request timed out.")

        if response.status_code != 200:
            raise APIError(
                status_code=response.status_code,
                message=response.text[:500],
            )

        data = response.json()
        assistant_content = data["choices"][0]["message"]["content"]

        self.add_message("assistant", assistant_content)
        return assistant_content

    def send_message_stream(self, content: str) -> Generator[str, None, None]:
        """Send a user message and stream tokens as they arrive.

        Args:
            content: The user's message text.

        Yields:
            Text tokens as they arrive from the API.
        """
        self.add_message("user", content)

        try:
            with httpx.stream(
                "POST",
                f"{self.api_base}/chat/completions",
                json={
                    "model": "hermes",
                    "messages": self._messages,
                    "stream": True,
                },
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=120.0,
            ) as response:
                if response.status_code != 200:
                    raise APIError(
                        status_code=response.status_code,
                        message=response.read().decode()[:500],
                    )

                full_response: list[str] = []
                for line in response.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]  # strip "data: " prefix
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk["choices"][0].get("delta", {})
                        token = delta.get("content", "")
                        if token:
                            full_response.append(token)
                            yield token
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue

                self.add_message("assistant", "".join(full_response))

        except httpx.ConnectError as e:
            raise ConnectionError(f"Failed to connect to API: {e}")

    # ── Persistence ────────────────────────────────────────────

    def save(self, path: str) -> None:
        """Save the session to a JSON file.

        Args:
            path: File path to save to.
        """
        data = {
            "api_base": self.api_base,
            "messages": self._messages,
            "saved_at": time.time(),
        }
        Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False))

    @classmethod
    def load(cls, path: str) -> ChatSession:
        """Load a session from a JSON file.

        Args:
            path: File path to load from.

        Returns:
            A new ChatSession with restored history.
        """
        data = json.loads(Path(path).read_text())
        session = cls(api_base=data.get("api_base", ""))
        session._messages = data.get("messages", [])
        return session
