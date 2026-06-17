"""
ARLI Academy — Meta-Harness.

The harness itself is an agent: it loads levels, runs evaluations,
produces scores, and generates feedback. It's the "harness that trains harnesses."
"""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path
from typing import Any

from .grader import Grader
from .levels.base import BaseLevel, LevelResult, TestResult
from .runner import LevelRunner


class Harness:
    """Meta-harness for ARLI Academy.

    Usage:
        harness = Harness()
        result = harness.evaluate_level(1, "path/to/trainee_chat.py")
        print(result.feedback)
    """

    def __init__(self):
        self._grader = Grader()
        self._runner = LevelRunner()
        self._level_registry: dict[int, type[BaseLevel]] = {}

    def register_level(self, level_cls: type[BaseLevel]) -> None:
        """Register a level class."""
        self._level_registry[level_cls.number] = level_cls

    def discover_levels(self) -> None:
        """Auto-discover all levels from academy/levels/."""
        levels_dir = Path(__file__).parent / "levels"
        for d in sorted(levels_dir.iterdir()):
            if d.is_dir() and d.name.startswith("level_"):
                init_file = d / "__init__.py"
                if init_file.exists():
                    module_path = f"academy.levels.{d.name}"
                    mod = importlib.import_module(module_path)
                    # Look for a class that extends BaseLevel
                    for attr in dir(mod):
                        obj = getattr(mod, attr)
                        if (
                            isinstance(obj, type)
                            and issubclass(obj, BaseLevel)
                            and obj is not BaseLevel
                        ):
                            self.register_level(obj)

    def evaluate_level(
        self,
        level_number: int,
        trainee_path: str,
    ) -> LevelResult:
        """Evaluate a trainee implementation against a level.

        Args:
            level_number: Which level (1-12)
            trainee_path: Path to the trainee's Python module
        """
        if level_number not in self._level_registry:
            return LevelResult(
                level=level_number,
                level_name="unknown",
                passed=False,
                total_score=0.0,
                test_results=[],
                feedback=f"Level {level_number} not found in registry. Available: {sorted(self._level_registry.keys())}",
            )

        level_cls = self._level_registry[level_number]
        level = level_cls()

        # Check prerequisites
        if level.required_levels:
            # In full implementation, check cert store
            pass

        # Load trainee module
        trainee_path = Path(trainee_path).resolve()
        if not trainee_path.exists():
            return LevelResult(
                level=level_number,
                level_name=level.name,
                passed=False,
                total_score=0.0,
                test_results=[],
                feedback=f"Trainee module not found: {trainee_path}",
            )

        # Import trainee module dynamically
        spec = importlib.util.spec_from_file_location(
            f"trainee_level_{level_number}", trainee_path
        )
        if spec is None or spec.loader is None:
            return LevelResult(
                level=level_number,
                level_name=level.name,
                passed=False,
                total_score=0.0,
                test_results=[],
                feedback=f"Failed to load trainee module: {trainee_path}",
            )

        trainee_module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = trainee_module
        spec.loader.exec_module(trainee_module)

        # Run evaluation
        test_results: list[TestResult] = []
        try:
            test_results = level.evaluate(trainee_module)
        except Exception as e:
            test_results.append(
                TestResult(
                    name="evaluation_crash",
                    passed=False,
                    score=0.0,
                    message=f"Evaluation crashed: {e}",
                )
            )

        # Grade
        result = level.final_grade(test_results)

        # LLM-powered feedback enrichment
        enriched = self._grader.enrich_feedback(result, level)
        return enriched

    def run_all_levels(self, trainee_dir: str) -> list[LevelResult]:
        """Evaluate trainee across all available levels.

        Args:
            trainee_dir: Directory with trainee_level_*.py files
        """
        results: list[LevelResult] = []
        for lvl_num in sorted(self._level_registry.keys()):
            trainee_file = Path(trainee_dir) / f"trainee_level_{lvl_num:02d}.py"
            if trainee_file.exists():
                result = self.evaluate_level(lvl_num, str(trainee_file))
                results.append(result)
        return results

    def get_level_spec(self, level_number: int) -> str:
        """Get the specification for a level."""
        if level_number not in self._level_registry:
            return f"Level {level_number} not found."
        return self._level_registry[level_number]().spec()

    def print_level_spec(self, level_number: int) -> str:
        """Get a formatted spec with rubric."""
        if level_number not in self._level_registry:
            return f"Level {level_number} not found."
        level = self._level_registry[level_number]()
        rubric = level.rubric()
        spec = level.spec()

        out = [
            f"{'='*60}",
            f"  Level {level.number}: {level.name}",
            f"{'='*60}",
            f"",
            spec,
            f"",
            f"{'─'*60}",
            f"  Grading Rubric:",
            f"{'─'*60}",
        ]
        for category, weight in rubric.items():
            out.append(f"  {category}: {weight:.0%}")
        return "\n".join(out)

    def list_levels(self) -> list[dict]:
        """List all registered levels with metadata."""
        return [
            {
                "number": cls.number,
                "name": cls.name,
                "description": cls.description,
                "prerequisites": cls.required_levels,
            }
            for cls in sorted(
                self._level_registry.values(), key=lambda c: c.number
            )
        ]
