"""
ARLI Academy — Grader.

Provides LLM-powered feedback enrichment for evaluation results.
"""

from .levels.base import BaseLevel, LevelResult


class Grader:
    """Enriches evaluation results with LLM-powered feedback.

    In production, this calls an LLM (Hermes) to analyze failures
    and provide targeted improvement suggestions.
    """

    def enrich_feedback(self, result: LevelResult, level: BaseLevel) -> LevelResult:
        """Add AI-generated feedback to the result."""
        if result.passed:
            result.feedback += "\n\n" + self._generate_praise(result)
        else:
            result.feedback += "\n\n" + self._generate_coaching(result, level)
        return result

    def _generate_praise(self, result: LevelResult) -> str:
        """Generate encouraging feedback for passed levels."""
        score = result.total_score
        if score >= 95:
            return "🏆 **Mastery!** Your implementation exceeds expectations. The code is clean, all edge cases are handled, and you're ready to mentor others on this level."
        elif score >= 85:
            return "✅ **Proficient.** Solid implementation. A few minor improvements possible, but you've demonstrated clear understanding of the concepts."
        else:
            return "👍 **Competent.** You passed all required tests. Consider reviewing the reference implementation for optimization patterns."

    def _generate_coaching(self, result: LevelResult, level: BaseLevel) -> str:
        """Generate coaching feedback for failed levels."""
        failures = [t for t in result.test_results if not t.passed]
        num_pass = len([t for t in result.test_results if t.passed])

        lines = ["## 📋 Improvement Plan\n"]
        lines.append(f"**Progress:** {num_pass}/{len(result.test_results)} tests passing\n")

        for i, f in enumerate(failures, 1):
            lines.append(f"### Fix {i}: {f.name}")
            lines.append(f"**Error:** {f.message}")
            lines.append(f"**Tip:** Review the reference implementation in `{level.reference_implementation()}` for the expected pattern.\n")

        lines.append("---")
        lines.append("Run `arli-academy hint {level.number}` for conceptual guidance.")
        return "\n".join(lines)
