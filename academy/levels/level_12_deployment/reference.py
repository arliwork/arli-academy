"""Level 12 — Reference: Production Deployment"""
from dataclasses import dataclass, field
import json, time, os
from pathlib import Path

@dataclass
class DeployConfig:
    model: str = "hermes"; provider: str = "vllm"; port: int = 8000
    replicas: int = 1; sandbox_image: str = "hermes-runtime:latest"
    observability_endpoint: str = ""

class ObservabilityTracer:
    def __init__(self, service_name: str = "hermes-agent"):
        self.service = service_name; self._spans: list[dict] = []
    def trace(self, operation: str, duration_ms: float, status: str = "ok", metadata: dict = None):
        self._spans.append({"service":self.service,"operation":operation,"duration_ms":duration_ms,"status":status,"metadata":metadata or {},"ts":time.time()})
    def summary(self) -> dict:
        ops = {}
        for s in self._spans:
            o = s["operation"]
            if o not in ops: ops[o] = {"count":0,"total_ms":0,"errors":0}
            ops[o]["count"]+=1; ops[o]["total_ms"]+=s["duration_ms"]
            if s["status"]!="ok": ops[o]["errors"]+=1
        return {"service":self.service,"operations":ops,"total_spans":len(self._spans)}

class AlertManager:
    def __init__(self): self._alerts: list[dict] = []; self._rules: list[dict] = []
    def add_rule(self, metric: str, threshold: float, condition: str = "gt"):
        self._rules.append({"metric":metric,"threshold":threshold,"condition":condition})
    def check(self, metrics: dict) -> list[dict]:
        triggered = []
        for rule in self._rules:
            val = metrics.get(rule["metric"], 0)
            if (rule["condition"]=="gt" and val>rule["threshold"]) or (rule["condition"]=="lt" and val<rule["threshold"]):
                alert = {"rule":rule,"value":val,"ts":time.time()}
                self._alerts.append(alert); triggered.append(alert)
        return triggered

class SessionStore:
    def __init__(self, store_dir: str):
        self.dir = Path(store_dir); self.dir.mkdir(parents=True,exist_ok=True)
    def save(self, session_id: str, messages: list[dict], metadata: dict = None) -> str:
        path = self.dir / f"{session_id}.json"
        path.write_text(json.dumps({"session_id":session_id,"messages":messages,"metadata":metadata or {},"saved_at":time.time()},indent=2))
        return str(path)
    def load(self, session_id: str) -> dict:
        path = self.dir / f"{session_id}.json"
        if not path.exists(): raise FileNotFoundError(f"Session {session_id} not found.")
        return json.loads(path.read_text())
    def list_sessions(self) -> list[str]:
        return [p.stem for p in self.dir.glob("*.json")]

class CanaryDeployer:
    def __init__(self, tracer: ObservabilityTracer, alerts: AlertManager):
        self.tracer = tracer; self.alerts = alerts; self._traffic_split = 0.0
    def promote(self, new_version: str, steps: int = 5) -> list[dict]:
        history = []
        for i in range(1, steps+1):
            pct = i * (100//steps)
            self._traffic_split = pct / 100.0
            self.tracer.trace("canary_promote", 0, metadata={"version":new_version,"traffic_pct":pct})
            history.append({"step":i,"pct":pct,"status":"ok"})
            alerts_check = self.alerts.check({"error_rate": 0.01 * i})
        return history
