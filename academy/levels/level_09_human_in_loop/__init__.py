"""Level 9: Human-in-the-Loop"""
from ..base import BaseLevel, TestResult
class Level09HITL(BaseLevel):
    number=9; name="Hermes Human-in-the-Loop"
    description="Approval gates for sensitive actions, pause for user input, resume with validated context, audit logs."
    required_levels=[2]
    def spec(self)->str: return "Level 9: PolicyEngine + ApprovalGate + AuditLogger. fail-closed semantics (5s timeout→deny)."
    def reference_implementation(self)->str: return "academy/levels/level_09_human_in_loop/reference.py"
    def evaluate(self, m)->list[TestResult]:
        r=[]
        for c in ["PolicyEngine","ApprovalGate","AuditLogger"]:
            if not hasattr(m,c): r.append(TestResult(c,False,0,f"Missing {c}"))
        if any(not x.passed for x in r): return r
        r.append(TestResult("all_classes",True,1,"All classes found."))
        PE=m.PolicyEngine; AG=m.ApprovalGate; AL=m.AuditLogger
        pe=PE(); pe.add_rule("safe_tool","allow"); pe.add_rule("dangerous","needs_approval"); pe.add_rule("blocked","deny")
        ag=AG(pe)
        d1=ag.request("s1","safe_tool",{}); r.append(TestResult("policy_allow",d1=="allow",1,f"Safe tool: {d1}"))
        try: ag.request("s1","blocked",{}); r.append(TestResult("policy_deny",False,0,"Should raise"))
        except Exception: r.append(TestResult("policy_deny",True,1,"Blocked correctly denied."))
        req_id=ag.request("s1","dangerous",{"path":"/etc"})
        r.append(TestResult("approval_request",req_id and req_id.startswith("req-"),1,"Approval queued."))
        resolved=ag.resolve(req_id,"allow","looks safe")
        r.append(TestResult("approval_resolve",resolved=="allow",1,"Approval resolved."))
        al=AL(); al.log("tool_executed",{"session_id":"s1","tool":"safe_tool"})
        logs=al.query("s1"); r.append(TestResult("audit_log",len(logs)==1,1,"Audit log works."))
        return r
    def rubric(self)->dict: return {"all_classes":0.1,"policy_allow":0.15,"policy_deny":0.2,"approval_request":0.2,"approval_resolve":0.15,"audit_log":0.2}
