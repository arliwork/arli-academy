"""
Trainee implementation — Level 1 (deliberately incomplete for testing).

This has a few bugs: missing ConnectionError export, no stream method.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Generator

import httpx


class APIError(Exception):
    def __init__(self, status_code: int, message: str = ""):
        self.status_code = status_code
        super().__init__(f"API error {status_code}: {message}")


# BUG: Missing ConnectionError export — test should catch this


class ChatSession:
    VALID_ROLES = {"system", "user", "assistant"}

    def __init__(self, system_prompt: str = "", api_base: str = "", api_key: str = ""):
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self._messages: list[dict[str, str]] = []
        if system_prompt:
            self.add_message("system", system_prompt)

    @property
    def messages(self) -> list[dict[str, str]]:
        return list(self._messages)

    def add_message(self, role: str, content: str) -> None:
        if role not in self.VALID_ROLES:
            raise ValueError(f"Invalid role: {role}")
        if not content or not content.strip():
            raise ValueError("Content must not be empty.")
        self._messages.append({"role": role, "content": content.strip()})

    def send_message(self, content: str) -> str:
        self.add_message("user", content)
        try:
            response = httpx.post(
                f"{self.api_base}/chat/completions",
                json={"model": "hermes", "messages": self._messages, "stream": False},
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                timeout=60.0,
            )
        except httpx.ConnectError:
            # BUG: raises generic Exception instead of ConnectionError
            raise Exception("Connection failed")
        if response.status_code != 200:
            raise APIError(status_code=response.status_code)
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        self.add_message("assistant", content)
        return content

    # BUG: Missing send_message_stream method — test should catch this

    def save(self, path: str) -> None:
        data = {"api_base": self.api_base, "messages": self._messages, "saved_at": time.time()}
        Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False))

    @classmethod
    def load(cls, path: str) -> ChatSession:
        data = json.loads(Path(path).read_text())
        session = cls(api_base=data.get("api_base", ""))
        session._messages = data.get("messages", [])
        return session
