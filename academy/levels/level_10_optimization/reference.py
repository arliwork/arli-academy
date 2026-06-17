"""Level 10 — Reference: Cost + Latency Optimization"""
from dataclasses import dataclass, field
from typing import Optional
import time, threading

@dataclass
class TokenBudget:
    max_tokens: int; used: int = 0
    def can_spend(self, tokens: int) -> bool: return (self.used + tokens) <= self.max_tokens
    def spend(self, tokens: int) -> bool:
        if self.can_spend(tokens): self.used += tokens; return True
        return False

class ModelRouter:
    def __init__(self): self._models: dict[str, dict] = {}
    def register(self, name: str, cost_per_1k: float, latency_ms: float, quality: float):
        self._models[name] = {"cost": cost_per_1k, "latency": latency_ms, "quality": quality}
    def route(self, task_complexity: float, budget: TokenBudget) -> str:
        for name in sorted(self._models, key=lambda n: self._models[n]["cost"]):
            if task_complexity < 0.3: return name
            if self._models[name]["quality"] >= task_complexity: return name
        return list(self._models.keys())[0] if self._models else "default"

class CostTracker:
    def __init__(self): self._records: list[dict] = []; self._lock = threading.Lock()
    def record(self, model: str, tokens: int, cost: float):
        with self._lock: self._records.append({"model":model,"tokens":tokens,"cost":cost,"ts":time.time()})
    @property
    def total_cost(self) -> float: return sum(r["cost"] for r in self._records)
    def per_task(self) -> dict: return {r["model"]: sum(x["cost"] for x in self._records if x["model"]==r["model"]) for r in self._records}

class KVCache:
    def __init__(self, max_entries: int = 1000): self._cache: dict[str, tuple] = {}; self.max = max_entries
    def get(self, key: str) -> Optional[str]:
        if key in self._cache: val, _ = self._cache[key]; return val
        return None
    def set(self, key: str, value: str):
        if len(self._cache) >= self.max: self._cache.pop(next(iter(self._cache)))
        self._cache[key] = (value, time.time())
