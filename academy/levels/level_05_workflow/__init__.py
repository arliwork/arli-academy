"""
Level 5: Hermes Multi-Step Workflow / Skills Registry

Chain multiple tool calls sequentially, pass outputs between steps,
handle state dependencies, track progress. Also covers the Hermes
pattern of separating tool registration from toolset exposure.
"""

from ..base import BaseLevel, TestResult


class Level05Workflow(BaseLevel):
    number = 5
    name = "Hermes Multi-Step Workflow & Skills Registry"
    description = (
        "Chain multiple tool calls, pass outputs between steps, "
        "handle state dependencies, track progress. Separates tool "
        "registration from per-run exposure (Hermes toolset pattern)."
    )
    required_levels = [1, 2, 4]

    def spec(self) -> str:
        return """
# Level 5: Multi-Step Workflow & Skills Registry

## What You Must Build

### Part A: Skills Registry (Hermes toolset pattern)

A `SkillRegistry` that separates registration from per-run exposure:
- Tools register into a central registry at import time
- A separate `Toolset` layer decides what the model sees in a given run
- Each profile/scenario gets its own enabled tool footprint
- Skill manifests include: name, description, input_schema, output_schema, examples, error_codes

### Part B: Workflow Engine

A `WorkflowEngine` that chains tool calls:
- Define workflows as DAGs of steps
- Each step: name, tool, input_mapping, output_key, on_failure
- Engine resolves dependencies, executes in order, passes outputs between steps
- Supports parallel execution of independent steps
- Tracks progress: pending → running → completed → failed

### Requirements

1. **SkillManifest** — defines a tool/skill:
   - name, version, description
   - input_schema (JSON Schema)
   - output_schema (JSON Schema)
   - examples (list of input/output pairs)
   - error_codes (list of possible errors with descriptions)

2. **SkillRegistry**:
   - `register(manifest, fn)` — add skill
   - `get(name) -> (manifest, fn)`
   - `list_all() -> list[SkillManifest]`
   - `to_toolset(names: list[str]) -> Toolset` — create a scoped exposure

3. **Toolset**:
   - `to_openai_format() -> list[dict]` — OpenAI function definitions
   - `execute(name, args) -> Any` — execute a tool from this set
   - Raises `ToolNotInToolsetError` if tool not in this set

4. **WorkflowStep**:
   - name, tool_name, input_mapping (dict of step_name.field → param_name)
   - output_key (where to store result in workflow state)
   - on_failure: "abort" | "skip" | "retry"

5. **WorkflowEngine**:
   - `load(workflow_def: dict) -> WorkflowEngine`
   - `run(input_data: dict) -> WorkflowResult` — execute the DAG
   - Tracks state per step: pending, running, completed, failed, skipped
   - `progress() -> dict` — current state of all steps
"""

    def reference_implementation(self) -> str:
        return "academy/levels/level_05_workflow/reference.py"

    def evaluate(self, trainee_module) -> list[TestResult]:
        results = []
        required = ["SkillManifest", "SkillRegistry", "Toolset", "WorkflowStep", "WorkflowEngine"]
        for cls in required:
            if not hasattr(trainee_module, cls):
                results.append(TestResult(name=f"class_{cls}", passed=False, score=0.0, message=f"Missing {cls}."))
        if any(not r.passed for r in results):
            return results
        results.append(TestResult(name="all_classes", passed=True, score=1.0, message="All required classes found."))

        SkillManifest = trainee_module.SkillManifest
        SkillRegistry = trainee_module.SkillRegistry
        Toolset = trainee_module.Toolset
        WorkflowStep = trainee_module.WorkflowStep
        WorkflowEngine = trainee_module.WorkflowEngine

        # ── Skill Registration ───────────────────
        reg = SkillRegistry()
        manifest = SkillManifest(
            name="search", version="1.0", description="Search documents",
            input_schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
            output_schema={"type": "string"},
            examples=[{"input": {"query": "test"}, "output": "results"}],
            error_codes=["QUERY_TOO_LONG", "INDEX_UNAVAILABLE"],
        )
        reg.register(manifest, lambda query: f"Found: {query}")
        toolset = reg.to_toolset(["search"])

        fmt = toolset.to_openai_format()
        fmt_ok = len(fmt) == 1 and fmt[0]["function"]["name"] == "search"
        results.append(TestResult(name="toolset_format", passed=fmt_ok, score=1.0 if fmt_ok else 0.0,
                        message="Toolset exports OpenAI format." if fmt_ok else "Wrong format."))

        r = toolset.execute("search", {"query": "hello"})
        results.append(TestResult(name="toolset_execute", passed="hello" in str(r), score=1.0,
                        message=f"Toolset executed: {r}"))

        # Tool not in toolset
        try:
            toolset.execute("nonexistent", {})
            results.append(TestResult(name="toolset_not_in_set", passed=False, score=0.0,
                            message="No error for tool not in toolset."))
        except Exception:
            results.append(TestResult(name="toolset_not_in_set", passed=True, score=1.0,
                            message="Correctly rejected tool not in toolset."))

        # ── Workflow ─────────────────────────────
        wf_def = {
            "name": "research_pipeline",
            "steps": [
                {"name": "search_docs", "tool": "search", "input_mapping": {"input.query": "query"}, "output_key": "docs", "on_failure": "abort"},
                {"name": "summarize", "tool": "search", "input_mapping": {"input.query": "docs"}, "output_key": "summary", "on_failure": "skip"},
            ]
        }
        try:
            engine = WorkflowEngine(toolset)
            engine.load(wf_def)
            wf_result = engine.run({"query": "AI agents"})
            has_result = hasattr(wf_result, 'state') or hasattr(wf_result, 'steps')
            results.append(TestResult(name="workflow_runs", passed=has_result, score=1.0 if has_result else 0.5,
                            message="Workflow executed." if has_result else "Workflow result missing state."))
        except Exception as e:
            results.append(TestResult(name="workflow_runs", passed=False, score=0.0,
                            message=f"Workflow crashed: {e}"))

        # Progress tracking
        try:
            prog = engine.progress()
            has_progress = isinstance(prog, dict) and len(prog) > 0
            results.append(TestResult(name="workflow_progress", passed=has_progress, score=1.0,
                            message=f"Progress: {list(prog.keys())}" if has_progress else "No progress data."))
        except Exception as e:
            results.append(TestResult(name="workflow_progress", passed=False, score=0.0,
                            message=f"Progress crashed: {e}"))

        return results

    def rubric(self) -> dict[str, float]:
        return {"all_classes": 0.10, "toolset_format": 0.15, "toolset_execute": 0.15,
                "toolset_not_in_set": 0.15, "workflow_runs": 0.25, "workflow_progress": 0.20}
