"""
Level 5 — Reference: Skills Registry & Workflow Engine
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable
from collections import deque


@dataclass
class SkillManifest:
    name: str
    version: str
    description: str
    input_schema: dict
    output_schema: dict
    examples: list[dict] = field(default_factory=list)
    error_codes: list[str] = field(default_factory=list)


class ToolNotInToolsetError(Exception):
    pass


class SkillRegistry:
    def __init__(self):
        self._skills: dict[str, tuple[SkillManifest, Callable]] = {}

    def register(self, manifest: SkillManifest, fn: Callable) -> None:
        self._skills[manifest.name] = (manifest, fn)

    def get(self, name: str) -> tuple[SkillManifest, Callable]:
        if name not in self._skills:
            raise ToolNotInToolsetError(f"Skill '{name}' not found.")
        return self._skills[name]

    def list_all(self) -> list[SkillManifest]:
        return [m for m, _ in self._skills.values()]

    def to_toolset(self, names: list[str]) -> "Toolset":
        selected = {}
        for name in names:
            if name in self._skills:
                selected[name] = self._skills[name]
        return Toolset(selected)


class Toolset:
    def __init__(self, skills: dict[str, tuple[SkillManifest, Callable]]):
        self._skills = skills

    def to_openai_format(self) -> list[dict]:
        return [{
            "type": "function",
            "function": {
                "name": m.name, "description": m.description,
                "parameters": m.input_schema,
            }
        } for m, _ in self._skills.values()]

    def execute(self, name: str, args: dict) -> Any:
        if name not in self._skills:
            raise ToolNotInToolsetError(f"Tool '{name}' not in this toolset.")
        _, fn = self._skills[name]
        return fn(**args)


@dataclass
class WorkflowStep:
    name: str
    tool: str
    input_mapping: dict[str, str]
    output_key: str
    on_failure: str = "abort"


@dataclass
class WorkflowResult:
    state: dict[str, str]
    data: dict[str, Any]
    error: str = ""


class WorkflowEngine:
    def __init__(self, toolset: Toolset):
        self.toolset = toolset
        self.steps: list[WorkflowStep] = []
        self._state: dict[str, str] = {}
        self._state_data: dict[str, Any] = {}

    def load(self, workflow_def: dict) -> None:
        self.steps = [
            WorkflowStep(**s) for s in workflow_def.get("steps", [])
        ]

    def run(self, input_data: dict) -> WorkflowResult:
        self._state_data = dict(input_data)
        self._state = {s.name: "pending" for s in self.steps}

        for step in self.steps:
            self._state[step.name] = "running"

            # Resolve input mapping
            args = {}
            for param_path, var_name in step.input_mapping.items():
                parts = param_path.split(".")
                if parts[0] == "input":
                    args[parts[1]] = self._state_data.get(parts[1], "")
                else:
                    args[param_path] = self._state_data.get(param_path, "")

            try:
                result = self.toolset.execute(step.tool, args)
                self._state_data[step.output_key] = result
                self._state[step.name] = "completed"
            except Exception as e:
                if step.on_failure == "abort":
                    self._state[step.name] = "failed"
                    return WorkflowResult(state=dict(self._state), data=dict(self._state_data), error=str(e))
                elif step.on_failure == "skip":
                    self._state[step.name] = "skipped"
                else:
                    self._state[step.name] = "failed"

        return WorkflowResult(state=dict(self._state), data=dict(self._state_data))

    def progress(self) -> dict:
        return dict(self._state)
