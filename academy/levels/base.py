"""
ARLI Academy — Base Level.

Each level defines:
- spec: what the trainee must build
- reference: a working implementation
- tests: automated checks
- rubric: scoring criteria
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class TestResult:
    name: str
    passed: bool
    score: float       # 0.0 to 1.0
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class LevelResult:
    level: int
    level_name: str
    passed: bool
    total_score: float   # 0.0 to 100.0
    test_results: list[TestResult]
    feedback: str = ""
    certification_ready: bool = False


class BaseLevel(ABC):
    """Base class for all 12 levels."""

    number: int
    name: str
    description: str
    required_levels: list[int] = []

    @abstractmethod
    def spec(self) -> str:
        """Return the specification — what the trainee must build."""
        ...

    @abstractmethod
    def reference_implementation(self) -> str:
        """Return path or code of the reference implementation."""
        ...

    @abstractmethod
    def evaluate(self, trainee_module: Any) -> list[TestResult]:
        """Run all tests against the trainee's implementation."""
        ...

    def rubric(self) -> dict[str, float]:
        """Return scoring weights per test category."""
        return {}

    def final_grade(self, results: list[TestResult]) -> LevelResult:
        """Compute final score from test results."""
        if not results:
            return LevelResult(
                level=self.number,
                level_name=self.name,
                passed=False,
                total_score=0.0,
                test_results=[],
                feedback="No tests executed.",
            )

        total = sum(r.score for r in results)
        max_score = len(results)
        normalized = (total / max_score) * 100.0 if max_score > 0 else 0.0
        all_passed = all(r.passed for r in results)
        cert_ready = normalized >= 80.0

        failures = [r for r in results if not r.passed]
        feedback_parts = []
        if all_passed:
            feedback_parts.append("🎉 All tests passed! You're ready for the next level.")
        else:
            feedback_parts.append(f"⚠️ {len(failures)}/{len(results)} tests failed:")
            for f in failures:
                feedback_parts.append(f"  • {f.name}: {f.message}")

        return LevelResult(
            level=self.number,
            level_name=self.name,
            passed=all_passed,
            total_score=round(normalized, 1),
            test_results=results,
            feedback="\n".join(feedback_parts),
            certification_ready=cert_ready,
        )
