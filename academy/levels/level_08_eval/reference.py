"""Level 8 — Reference: Evaluation Harness"""
from dataclasses import dataclass, field
from typing import Any, Callable
import time

@dataclass
class EvalCase:
    name: str; prompt: str; expected_tool: str; expected_args: dict; min_accuracy: float = 0.8

@dataclass
class EvalResult:
    case_name: str; passed: bool; accuracy: float; latency_ms: float; error: str = ""

class EvalHarness:
    def __init__(self): self.cases: list[EvalCase] = []
    def add_case(self, case: EvalCase): self.cases.append(case)
    def run(self, agent) -> list[EvalResult]:
        results = []
        for case in self.cases:
            start = time.time()
            try:
                resp = agent.run(case.prompt)
                elapsed = (time.time()-start)*1000
                accuracy = 1.0 if case.expected_tool in str(resp) else 0.0
                results.append(EvalResult(case.name, accuracy>=case.min_accuracy, accuracy, elapsed))
            except Exception as e:
                results.append(EvalResult(case.name, False, 0.0, (time.time()-start)*1000, str(e)))
        return results

class RegressionTester:
    def __init__(self, harness: EvalHarness): self.harness = harness
    def compare(self, agent_v1, agent_v2) -> dict:
        r1 = self.harness.run(agent_v1)
        r2 = self.harness.run(agent_v2)
        regressions = [r1[i].case_name for i in range(len(r1)) if r1[i].passed and not r2[i].passed]
        return {"v1_score": sum(r.passed for r in r1)/len(r1) if r1 else 0,
                "v2_score": sum(r.passed for r in r2)/len(r2) if r2 else 0,
                "regressions": regressions, "improvements": sum(1 for i in range(len(r1)) if not r1[i].passed and r2[i].passed)}
