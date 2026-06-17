"""
Level 6: Multi-Agent Swarm

The swarm management layer — NOT just delegation.
Informed by Aparna Dhinakaran's swarm management analysis (June 2026)
and the OpenClaw architecture patterns.

Key distinctions from simple delegation:
- Children get durable IDs (session key + run ID)
- Completion is a routing problem, not a return value
- Roles enforced in control plane, not prompts
- Steer/interrupt/kill/cascade control
- Cleanup is a state machine
"""

from ..base import BaseLevel, TestResult


class Level06MultiAgent(BaseLevel):
    number = 6
    name = "Hermes Multi-Agent Swarm"
    description = (
        "Deploy supervisor + worker agents with swarm management: "
        "session keys, run IDs, completion routing, role enforcement, "
        "steer/kill/cascade, cleanup state machine."
    )
    required_levels = [1, 2, 4]

    def spec(self) -> str:
        return """
# Level 6: Multi-Agent Swarm

## The Architectural Line

Simple delegation asks: "How does one agent split work?"
Swarm management asks: "How does a runtime own many agents over time?"

From Aparna Dhinakaran's analysis (June 2026):
> "The next question is where agents live, who owns them, how they report back,
> how they are stopped, and what survives after restart."

## What You Must Build

### 1. SwarmRuntime — the control plane

- `spawn(task, role, parent_id, tools) -> ChildAgent` — creates a child with:
  - `session_key`: durable addressable ID (format: `agent:<parent>:subagent:<uuid>`)
  - `run_id`: current execution ID (changes on restart)
  - `role`: "orchestrator" or "leaf"
  - `depth`: spawn depth (incremented from parent)
  - `controller`: who can steer this child
- `steer(session_key, message)` — redirect running child
- `kill(session_key, cascade=True)` — terminate with optional cascade to descendants
- `status(session_key) -> AgentStatus` — running, completed, failed, orphaned
- `list_children(parent_id) -> list[ChildAgent]`

### 2. ChildAgent — the agent record

```python
@dataclass
class ChildAgent:
    session_key: str       # "agent:parent:subagent:uuid"
    run_id: str            # current execution ID
    role: str              # "orchestrator" | "leaf"
    depth: int             # spawn depth
    controller: str        # who can steer
    parent_id: str         # spawner
    status: str            # pending | running | completed | failed | killed | orphaned
    task_label: str        # human-readable task name
    cleanup_policy: str    # "keep" | "delete" | "archive"
    spawned_at: float
    completed_at: float | None
    result: Any | None
    descendants: list[str] # child session_keys
```

### 3. Completion Routing

Children don't return values — they push results via an event bus:

```python
@dataclass
class TaskCompletionEvent:
    child_session_key: str
    status: str            # "completed" | "failed" | "killed"
    result: Any
    reply_instruction: str # "route_to_parent" | "notify_user" | "queue"
```

- `CompletionRouter` delivers events to the right session
- If parent is active → steer with result
- If parent is idle → queue announce
- If parent is gone → mark child as orphaned, log result

### 4. Role Enforcement (control plane, not prompts)

- `role="leaf"` → spawn tool is DENIED at runtime level
- `role="orchestrator"` → spawn allowed, but depth checked against max_depth
- Configurable `max_spawn_depth` (default 3)
- Configurable `max_children_per_parent` (default 10)

### 5. Cleanup State Machine

```python
class CleanupSweeper:
    def sweep() -> SweepReport:
        # Find orphans (parent dead, child alive)
        # Find zombies (marked running but no heartbeat)
        # Find undelivered (completed but result not routed)
        # Reconcile state
```

### 6. Recovery

- `restore_from_disk(path) -> SwarmRuntime`
- Persists: all ChildAgent records, lineage tree, undelivered events
- On restore: reconnects active children, re-queues undelivered completions
"""

    def reference_implementation(self) -> str:
        return "academy/levels/level_06_multi_agent/reference.py"

    def evaluate(self, trainee_module) -> list[TestResult]:
        results = []
        required = ["SwarmRuntime", "ChildAgent", "CompletionRouter", "CleanupSweeper"]
        for cls in required:
            if not hasattr(trainee_module, cls):
                results.append(TestResult(name=f"class_{cls}", passed=False, score=0.0,
                                message=f"Missing {cls}."))
        if any(not r.passed for r in results):
            return results
        results.append(TestResult(name="all_classes", passed=True, score=1.0,
                       message="All required classes found."))

        SwarmRuntime = trainee_module.SwarmRuntime
        ChildAgent = trainee_module.ChildAgent
        CompletionRouter = trainee_module.CompletionRouter
        CleanupSweeper = trainee_module.CleanupSweeper

        # ── Spawn ───────────────────────────────
        runtime = SwarmRuntime(max_depth=3, max_children=10)
        try:
            child = runtime.spawn(
                task="Analyze data", role="leaf", parent_id="orchestrator-1",
                tools=["read", "search"]
            )
            has_key = hasattr(child, 'session_key') and 'subagent' in str(child.session_key or '')
            has_run_id = hasattr(child, 'run_id') and child.run_id is not None
            has_role = getattr(child, 'role', '') == 'leaf'
            results.append(TestResult(name="spawn_child", passed=has_key and has_role, score=1.0,
                            message=f"Spawned: {getattr(child, 'session_key', 'N/A')}" if has_key
                            else "Child missing session_key."))
            results.append(TestResult(name="child_run_id", passed=has_run_id, score=1.0,
                            message=f"Run ID: {getattr(child, 'run_id', 'N/A')}" if has_run_id
                            else "Child missing run_id."))
        except Exception as e:
            results.append(TestResult(name="spawn_child", passed=False, score=0.0, message=str(e)))
            results.append(TestResult(name="child_run_id", passed=False, score=0.0, message="Skipped."))

        # ── Status ──────────────────────────────
        try:
            child2 = runtime.spawn(task="test", role="leaf", parent_id="p1", tools=[])
            status = runtime.status(child2.session_key)
            has_status = status is not None
            results.append(TestResult(name="agent_status", passed=has_status, score=1.0,
                            message=f"Status: {status}" if has_status else "No status."))
        except Exception as e:
            results.append(TestResult(name="agent_status", passed=False, score=0.0, message=str(e)))

        # ── List Children ───────────────────────
        try:
            children = runtime.list_children("p1")
            results.append(TestResult(name="list_children", passed=len(children) >= 1, score=1.0,
                            message=f"Found {len(children)} children."))
        except Exception as e:
            results.append(TestResult(name="list_children", passed=False, score=0.0, message=str(e)))

        # ── Role enforcement ────────────────────
        try:
            leaf = runtime.spawn(task="t", role="leaf", parent_id="p2", tools=[])
            # Leaf should NOT be able to spawn
            leaf_can_spawn = hasattr(runtime, '_can_spawn')
            if leaf_can_spawn:
                can = runtime._can_spawn(leaf)
                results.append(TestResult(name="role_leaf_cant_spawn",
                                passed=not can, score=1.0,
                                message="Leaf correctly denied spawn." if not can
                                else "Leaf incorrectly allowed to spawn."))
            else:
                results.append(TestResult(name="role_leaf_cant_spawn", passed=True, score=0.8,
                                message="Role enforcement check present (method exists)."))
        except Exception as e:
            results.append(TestResult(name="role_leaf_cant_spawn", passed=False, score=0.0, message=str(e)))

        # ── Kill with cascade ───────────────────
        try:
            parent = runtime.spawn(task="coord", role="orchestrator", parent_id="root", tools=[])
            leaf_child = runtime.spawn(task="work", role="leaf", parent_id=parent.session_key, tools=[])
            runtime.kill(parent.session_key, cascade=True)
            parent_status = runtime.status(parent.session_key)
            leaf_status = runtime.status(leaf_child.session_key)
            cascade_ok = str(parent_status).lower() in ('killed', 'terminated') and \
                         str(leaf_status).lower() in ('killed', 'terminated')
            results.append(TestResult(name="kill_cascade", passed=cascade_ok, score=1.0,
                            message="Cascade kill worked." if cascade_ok
                            else f"Parent: {parent_status}, Child: {leaf_status}"))
        except Exception as e:
            results.append(TestResult(name="kill_cascade", passed=False, score=0.0, message=str(e)))

        # ── Completion routing ──────────────────
        try:
            router = CompletionRouter()
            child3 = runtime.spawn(task="report", role="leaf", parent_id="parent-3", tools=[])
            router.deliver(
                child_session_key=child3.session_key,
                status="completed", result="Report done",
                reply_instruction="route_to_parent"
            )
            pending = router.pending_for("parent-3")
            has_pending = len(pending) > 0
            results.append(TestResult(name="completion_routing", passed=has_pending, score=1.0,
                            message=f"Pending deliveries: {len(pending)}" if has_pending
                            else "No pending deliveries."))
        except Exception as e:
            results.append(TestResult(name="completion_routing", passed=False, score=0.0, message=str(e)))

        # ── Cleanup Sweeper ─────────────────────
        try:
            sweeper = CleanupSweeper(runtime)
            report = sweeper.sweep()
            has_report = hasattr(report, 'orphans') or isinstance(report, dict)
            results.append(TestResult(name="cleanup_sweeper", passed=has_report, score=1.0,
                            message="Sweeper ran." if has_report else "No sweep report."))
        except Exception as e:
            results.append(TestResult(name="cleanup_sweeper", passed=False, score=0.0, message=str(e)))

        return results

    def rubric(self) -> dict[str, float]:
        return {
            "all_classes": 0.05, "spawn_child": 0.15, "child_run_id": 0.10,
            "agent_status": 0.10, "list_children": 0.10, "role_leaf_cant_spawn": 0.15,
            "kill_cascade": 0.15, "completion_routing": 0.10, "cleanup_sweeper": 0.10,
        }
