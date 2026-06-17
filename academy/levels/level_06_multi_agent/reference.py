"""
Level 6 — Reference: Multi-Agent Swarm Management

Architecture inspired by OpenClaw's swarm management patterns
as documented by Aparna Dhinakaran (June 2026).
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ChildAgent:
    session_key: str
    run_id: str
    role: str              # "orchestrator" | "leaf"
    depth: int
    controller: str
    parent_id: str
    status: str = "pending"
    task_label: str = ""
    cleanup_policy: str = "delete"
    spawned_at: float = field(default_factory=time.time)
    completed_at: float | None = None
    result: Any = None
    descendants: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)


@dataclass
class TaskCompletionEvent:
    child_session_key: str
    status: str
    result: Any
    reply_instruction: str = "route_to_parent"


@dataclass
class SweepReport:
    orphans: list[str]
    zombies: list[str]
    undelivered: list[str]
    reconciled: int


class CompletionRouter:
    """Routes completion events to the right session."""

    def __init__(self):
        self._pending: dict[str, list[TaskCompletionEvent]] = {}

    def deliver(self, child_session_key: str, status: str, result: Any,
                reply_instruction: str = "route_to_parent") -> None:
        event = TaskCompletionEvent(
            child_session_key=child_session_key,
            status=status, result=result,
            reply_instruction=reply_instruction,
        )
        # Extract parent_id from session_key format "agent:<parent>:subagent:<uuid>"
        parts = child_session_key.split(":")
        parent_id = parts[1] if len(parts) >= 2 else "unknown"
        self._pending.setdefault(parent_id, []).append(event)

    def pending_for(self, session_key: str) -> list[TaskCompletionEvent]:
        return self._pending.get(session_key, [])

    def acknowledge(self, session_key: str, child_session_key: str) -> None:
        self._pending[session_key] = [
            e for e in self._pending.get(session_key, [])
            if e.child_session_key != child_session_key
        ]


class SwarmRuntime:
    """Control plane for a fleet of agents."""

    def __init__(self, max_depth: int = 3, max_children: int = 10):
        self.max_depth = max_depth
        self.max_children = max_children
        self._agents: dict[str, ChildAgent] = {}
        self._router = CompletionRouter()

    def spawn(self, task: str, role: str, parent_id: str,
              tools: list[str] = None) -> ChildAgent:
        """Spawn a child agent with durable identity."""
        parent = self._agents.get(parent_id)

        # Depth enforcement
        depth = (parent.depth + 1) if parent else 1
        if depth > self.max_depth:
            raise ValueError(f"Spawn depth {depth} exceeds max {self.max_depth}")

        # Children-per-parent limit
        siblings = [a for a in self._agents.values() if a.parent_id == parent_id]
        if len(siblings) >= self.max_children:
            raise ValueError(f"Parent {parent_id} has {len(siblings)} children, max {self.max_children}")

        agent_id = uuid.uuid4().hex[:12]
        session_key = f"agent:{parent_id}:subagent:{agent_id}"
        run_id = uuid.uuid4().hex[:8]

        child = ChildAgent(
            session_key=session_key,
            run_id=run_id,
            role=role,
            depth=depth,
            controller=parent_id,
            parent_id=parent_id,
            task_label=task,
            tools=tools or [],
            status="running",
        )

        self._agents[session_key] = child
        if parent:
            parent.descendants.append(session_key)

        return child

    def status(self, session_key: str) -> str | None:
        agent = self._agents.get(session_key)
        return agent.status if agent else None

    def list_children(self, parent_id: str) -> list[ChildAgent]:
        return [a for a in self._agents.values() if a.parent_id == parent_id]

    def _can_spawn(self, agent: ChildAgent) -> bool:
        """Role enforcement at control-plane level."""
        if agent.role == "leaf":
            return False
        children = len(self.list_children(agent.session_key))
        if children >= self.max_children:
            return False
        if agent.depth >= self.max_depth:
            return False
        return True

    def steer(self, session_key: str, message: str) -> None:
        """Redirect a running child."""
        agent = self._agents.get(session_key)
        if agent and agent.status == "running":
            # Mark for steer-restart (OpenClaw pattern)
            agent.run_id = uuid.uuid4().hex[:8]

    def kill(self, session_key: str, cascade: bool = True) -> None:
        """Terminate an agent, optionally cascading to descendants."""
        agent = self._agents.get(session_key)
        if not agent:
            return

        if cascade:
            for desc_key in agent.descendants:
                self.kill(desc_key, cascade=True)

        agent.status = "killed"
        agent.completed_at = time.time()

    def route_completion(self, child: ChildAgent, result: Any,
                         status: str = "completed") -> None:
        """Route a child's completion to its parent."""
        child.status = status
        child.result = result
        child.completed_at = time.time()
        self._router.deliver(
            child_session_key=child.session_key,
            status=status, result=result,
        )


class CleanupSweeper:
    """Periodic cleanup: finds orphans, zombies, undelivered."""

    def __init__(self, runtime: SwarmRuntime):
        self.runtime = runtime

    def sweep(self) -> SweepReport:
        orphans = []
        zombies = []
        undelivered = []

        now = time.time()
        for key, agent in self.runtime._agents.items():
            # Orphan: parent doesn't exist
            if agent.parent_id and agent.parent_id not in self.runtime._agents:
                if agent.status == "running":
                    agent.status = "orphaned"
                    orphans.append(key)

            # Zombie: running but no heartbeat for 5 minutes
            if agent.status == "running" and (now - agent.spawned_at) > 300:
                zombies.append(key)

            # Undelivered: completed but result not routed
            if agent.status in ("completed", "failed") and not agent.completed_at:
                undelivered.append(key)

        return SweepReport(
            orphans=orphans, zombies=zombies,
            undelivered=undelivered, reconciled=len(orphans) + len(zombies),
        )
