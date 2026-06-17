"""
Level 3 — Reference Implementation: Memory Module

Production patterns from: Pi, OpenClaw, Claude Code, Letta.
Convergent architecture as documented by Aparna Dhinakaran (Arize, June 2026).
"""

from __future__ import annotations

import json
import math
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


# ── Token Estimation ───────────────────────────────────────────────

def estimate_tokens(text: str, heuristic: str = "char/4") -> int:
    """Estimate token count from text.
    
    Uses the char/4 heuristic common across Pi, Claude Code, and Letta.
    """
    if heuristic == "char/4":
        return max(1, len(text) // 4)
    return len(text.split())


# ── ConversationBuffer ─────────────────────────────────────────────

class ConversationBuffer:
    """Short-term conversation memory with token tracking."""

    def __init__(self):
        self._messages: list[dict] = []

    def add(self, role: str, content: str, tool_call_id: str = None) -> int:
        """Add a message. Returns the index."""
        msg = {
            "role": role,
            "content": content,
            "timestamp": time.time(),
        }
        if tool_call_id is not None:
            msg["tool_call_id"] = tool_call_id
        self._messages.append(msg)
        return len(self._messages) - 1

    @property
    def messages(self) -> list[dict]:
        return list(self._messages)

    @property
    def token_count(self) -> int:
        total = 0
        for msg in self._messages:
            total += estimate_tokens(msg.get("content", ""))
            total += 4  # role + formatting overhead per message
        return total

    def slice(self, start: int, end: int) -> list[dict]:
        """Return a slice of messages by index."""
        return self._messages[start:end]

    def __len__(self) -> int:
        return len(self._messages)


# ── FileReader ─────────────────────────────────────────────────────

@dataclass
class FileReadResult:
    content: str
    total_lines: int
    total_bytes: int
    truncated: bool
    offset: int
    limit: int


class FileReader:
    """Reads files with hard caps and pagination.

    Patterns from all production harnesses:
    - Pi: 2000 lines / 50KB cap, continuation nudge
    - Claude Code: stat-before-read, 256KB byte gate + 25K token gate
    - Letta: stat-before-read, 10MB max, 2000 line cap, overflow to disk
    """

    def __init__(
        self,
        max_lines: int = 2000,
        max_bytes: int = 51200,
        max_file_bytes: int = 10_485_760,  # 10MB
        max_line_chars: int = 2000,
    ):
        self.max_lines = max_lines
        self.max_bytes = max_bytes
        self.max_file_bytes = max_file_bytes
        self.max_line_chars = max_line_chars

    def read(self, path: str, offset: int = 1, limit: int = None) -> FileReadResult:
        """Read a file with pagination.

        Args:
            path: File path.
            offset: 1-indexed start line.
            limit: Max lines to read (default: self.max_lines).
        """
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        file_bytes = file_path.stat().st_size
        if file_bytes > self.max_file_bytes:
            raise ValueError(
                f"File is {file_bytes} bytes, exceeds max {self.max_file_bytes}. "
                f"Use offset/limit or grep for large files."
            )

        if limit is None:
            limit = self.max_lines

        with open(path, "r") as f:
            all_lines = f.readlines()

        total_lines = len(all_lines)
        start_idx = offset - 1  # Convert to 0-indexed
        end_idx = min(start_idx + limit, total_lines)
        selected = all_lines[start_idx:end_idx]

        # Truncate long lines
        truncated_lines = []
        for line in selected:
            if len(line) > self.max_line_chars:
                truncated_lines.append(line[:self.max_line_chars] + "...[truncated]\n")
            else:
                truncated_lines.append(line)

        content = "".join(truncated_lines)

        # Enforce byte cap
        content_bytes = content.encode("utf-8")
        if len(content_bytes) > self.max_bytes:
            # Head-truncate to fit byte budget
            content = content_bytes[:self.max_bytes].decode("utf-8", errors="replace")

        truncated = end_idx < total_lines

        # Continuation nudge (Pi pattern)
        if truncated:
            next_offset = end_idx + 1
            content += (
                f"\n\n[Showing lines {offset}-{end_idx} of {total_lines}. "
                f"Use offset={next_offset} to continue.]"
            )

        return FileReadResult(
            content=content,
            total_lines=total_lines,
            total_bytes=file_bytes,
            truncated=truncated,
            offset=offset,
            limit=limit,
        )


# ── OversizedDataManager ───────────────────────────────────────────

class OversizedDataManager:
    """Persists oversized tool results outside context.

    Pattern: "persist oversized results outside context" — used by
    Pi, OpenClaw, Claude Code, and Arize's Alyx independently.
    """

    def __init__(self, overflow_dir: str, max_context_chars: int = 30000):
        self.overflow_dir = Path(overflow_dir)
        self.overflow_dir.mkdir(parents=True, exist_ok=True)
        self.max_context_chars = max_context_chars

    def process(self, content: str, tool_name: str) -> str:
        """Process tool output. If oversized, persist to disk and return preview.

        Returns:
            Either the original content (if it fits) or a preview with
            a reference to the overflow file.
        """
        if len(content) <= self.max_context_chars:
            return content

        # Write full content to overflow
        file_id = uuid.uuid4().hex[:12]
        overflow_path = self.overflow_dir / f"{tool_name}_{file_id}.txt"
        overflow_path.write_text(content)

        # Head+tail preview (OpenClaw / Claude Code pattern)
        head_size = self.max_context_chars * 75 // 100
        tail_size = self.max_context_chars * 25 // 100
        head = content[:head_size]
        tail = content[-tail_size:]

        preview = (
            f"{head}\n\n"
            f"... [{len(content) - head_size - tail_size} chars truncated] ...\n\n"
            f"{tail}\n\n"
            f"[Full output ({len(content)} chars) saved to: {overflow_path}]"
        )
        return preview

    def jq_drill(self, overflow_path: str, jq_expression: str) -> str:
        """Drill into a JSON overflow file with a jq-like path expression.

        Simple implementation — in production, use actual jq or jsonpath.
        """
        data = json.loads(Path(overflow_path).read_text())
        parts = jq_expression.strip(".").split(".")
        current = data
        for part in parts:
            if isinstance(current, dict):
                current = current.get(part, f"[key '{part}' not found]")
            elif isinstance(current, list) and part.isdigit():
                idx = int(part)
                current = current[idx] if idx < len(current) else f"[index {idx} out of range]"
            else:
                return f"[Cannot navigate: {part}]"
        return json.dumps(current, indent=2) if isinstance(current, (dict, list)) else str(current)


# ── ContextCompactor ───────────────────────────────────────────────

@dataclass
class CompactionResult:
    old_count: int
    new_count: int
    summary: str
    tokens_before: int
    tokens_after: int


class ContextCompactor:
    """LLM-powered context compaction with boundary safety.

    Patterns:
    - Pi/OpenClaw: keep recent N tokens, summarize the rest
    - Tool-call/result boundary safety: never cut inside a pair
    - Claude Code: structured 9-section summary prompt
    """

    def __init__(
        self,
        buffer: ConversationBuffer,
        max_tokens: int = 100_000,
        reserve_tokens: int = 16_000,
        keep_recent: int = 20_000,
    ):
        self.buffer = buffer
        self.max_tokens = max_tokens
        self.reserve_tokens = reserve_tokens
        self.keep_recent = keep_recent

    def should_compact(self) -> bool:
        """Check if compaction is needed."""
        return self.buffer.token_count > (self.max_tokens - self.reserve_tokens)

    def compact(self, summarizer_fn: Callable[[list[dict]], str]) -> CompactionResult:
        """Compact the buffer.

        Args:
            summarizer_fn: Function that takes messages and returns a summary string.
        """
        tokens_before = self.buffer.token_count
        old_count = len(self.buffer)

        # Walk backward from the end to find the keep boundary
        # Protect the most recent ~keep_recent tokens
        kept_messages = []
        kept_tokens = 0
        for msg in reversed(self.buffer.messages):
            msg_tokens = estimate_tokens(msg.get("content", "")) + 4
            if kept_tokens + msg_tokens > self.keep_recent:
                break
            kept_messages.insert(0, msg)
            kept_tokens += msg_tokens

        # Tool-call/result boundary safety (Pi/OpenClaw/Claude Code pattern):
        # If the first kept message is a tool result (role="tool"),
        # walk backward to include its tool call.
        if kept_messages and kept_messages[0].get("role") == "tool":
            # Find the tool call that precedes this result
            kept_start_idx = self.buffer.messages.index(kept_messages[0])
            for i in range(kept_start_idx - 1, -1, -1):
                candidate = self.buffer.messages[i]
                if candidate.get("role") == "assistant" and candidate.get("tool_calls"):
                    kept_messages.insert(0, candidate)
                    break

        # Everything before kept_messages is summarized
        kept_start_idx = self.buffer.messages.index(kept_messages[0])
        to_summarize = self.buffer.messages[:kept_start_idx]

        # Run the summarizer
        summary = summarizer_fn(to_summarize)

        # Rebuild buffer: summary as synthetic system message + kept tail
        self.buffer._messages = [
            {"role": "system", "content": f"[Previous conversation summary]\n{summary}", "timestamp": time.time()}
        ] + kept_messages

        tokens_after = self.buffer.token_count
        return CompactionResult(
            old_count=old_count,
            new_count=len(self.buffer),
            summary=summary,
            tokens_before=tokens_before,
            tokens_after=tokens_after,
        )


# ── SessionLineage ─────────────────────────────────────────────────

class SessionLineage:
    """Tracks parent-child session relationships across compactions.

    Hermes-unique pattern: on compaction, close current SQLite session row,
    create child session seeded by summary, rotate session ID, record lineage.
    """

    def __init__(self, session_id: str):
        self.session_id = session_id
        self._compactions: list[dict] = []
        self._parent_id: str | None = None

    def record_compaction(self, parent_id: str, tokens_before: int, tokens_after: int) -> None:
        """Record a compaction event that created this session."""
        self._parent_id = parent_id
        self._compactions.append({
            "parent_session_id": parent_id,
            "child_session_id": self.session_id,
            "timestamp": time.time(),
            "tokens_before": tokens_before,
            "tokens_after": tokens_after,
        })

    @property
    def lineage_chain(self) -> list[dict]:
        """Return the full compaction history."""
        return list(self._compactions)

    @property
    def root_session_id(self) -> str:
        """Walk up the chain to find the original session."""
        if not self._compactions:
            return self.session_id
        return self._compactions[0].get("parent_session_id", self.session_id)

    @property
    def depth(self) -> int:
        """How many compactions deep are we?"""
        return len(self._compactions)

    @property
    def is_compaction_child(self) -> bool:
        return len(self._compactions) > 0


# ── MemoryVectorStore ──────────────────────────────────────────────

@dataclass
class MemoryEntry:
    id: str
    text: str
    metadata: dict
    embedding: list[float] | None
    timestamp: float = field(default_factory=time.time)


class MemoryVectorStore:
    """Long-term memory with vector similarity + keyword fallback."""

    def __init__(self):
        self._entries: dict[str, MemoryEntry] = {}

    def add(self, text: str, metadata: dict, embedding: list[float] = None) -> str:
        """Add a memory entry. Returns the entry ID."""
        entry_id = uuid.uuid4().hex[:16]
        self._entries[entry_id] = MemoryEntry(
            id=entry_id,
            text=text,
            metadata=metadata,
            embedding=embedding,
        )
        return entry_id

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        min_score: float = 0.5,
    ) -> list[dict]:
        """Cosine similarity search. Falls back to keyword if scores are low."""
        scored = []
        for entry in self._entries.values():
            if entry.embedding is None:
                continue
            score = self._cosine_similarity(query_embedding, entry.embedding)
            if score >= min_score:
                scored.append({
                    "id": entry.id,
                    "text": entry.text,
                    "metadata": entry.metadata,
                    "score": score,
                })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    def keyword_search(self, query: str) -> list[dict]:
        """Fallback keyword search when vector similarity is low."""
        query_lower = query.lower()
        results = []
        for entry in self._entries.values():
            if query_lower in entry.text.lower():
                results.append({
                    "id": entry.id,
                    "text": entry.text,
                    "metadata": entry.metadata,
                    "score": 1.0,
                })
        # Also search metadata
        for entry in self._entries.values():
            for v in entry.metadata.values():
                if query_lower in str(v).lower():
                    if entry.id not in {r["id"] for r in results}:
                        results.append({
                            "id": entry.id,
                            "text": entry.text,
                            "metadata": entry.metadata,
                            "score": 0.7,
                        })
        return results

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)
