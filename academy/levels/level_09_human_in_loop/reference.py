"""Level 9 — Reference: Human-in-the-Loop"""
from dataclasses import dataclass
from typing import Any
import time

class PermissionDenied(Exception): pass
class GateUnavailable(Exception): pass

@dataclass
class ApprovalRequest:
    id: str; session_id: str; tool_name: str; args: dict; timestamp: float; status: str = "pending"

class PolicyEngine:
    def __init__(self): self._rules: dict[str, dict] = {}
    def add_rule(self, tool: str, action: str, params: dict = None):
        self._rules[tool] = {"action": action, "params": params or {}}
    def check(self, tool_name: str, args: dict, timeout: float = 5.0) -> str:
        rule = self._rules.get(tool_name, {})
        action = rule.get("action", "deny")
        if action == "allow": return "allow"
        if action == "deny": return "deny"
        if action == "needs_approval": return "needs_approval"
        return "deny"

class ApprovalGate:
    def __init__(self, policy: PolicyEngine):
        self.policy = policy; self._pending: dict[str, ApprovalRequest] = {}
    def request(self, session_id: str, tool_name: str, args: dict) -> str:
        decision = self.policy.check(tool_name, args)
        if decision == "needs_approval":
            req = ApprovalRequest(id=f"req-{len(self._pending)}", session_id=session_id, tool_name=tool_name, args=args, timestamp=time.time())
            self._pending[req.id] = req; return req.id
        if decision == "deny": raise PermissionDenied(f"Tool '{tool_name}' denied by policy.")
        return "allow"
    def resolve(self, request_id: str, decision: str, reason: str = "") -> str:
        if request_id in self._pending:
            self._pending[request_id].status = decision
        return decision

class AuditLogger:
    def __init__(self): self._log: list[dict] = []
    def log(self, event: str, details: dict): self._log.append({"event": event, "details": details, "ts": time.time()})
    def query(self, session_id: str = None) -> list[dict]:
        if session_id: return [e for e in self._log if e["details"].get("session_id")==session_id]
        return list(self._log)
