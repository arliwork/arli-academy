"""Level 12: Production Deployment"""
from ..base import BaseLevel, TestResult
class Level12Deploy(BaseLevel):
    number=12; name="Hermes Production Deployment"
    description="Deploy with vLLM/SGLang, observability tracing, alerts, canary testing, restartable sessions."
    required_levels=[1,3,11]
    def spec(self)->str: return "Level 12: ObservabilityTracer + AlertManager + SessionStore + CanaryDeployer."
    def reference_implementation(self)->str: return "academy/levels/level_12_deployment/reference.py"
    def evaluate(self, m)->list[TestResult]:
        r=[]
        for c in ["ObservabilityTracer","AlertManager","SessionStore","CanaryDeployer"]:
            if not hasattr(m,c): r.append(TestResult(c,False,0,f"Missing {c}"))
        if any(not x.passed for x in r): return r
        r.append(TestResult("all_classes",True,1,"All classes found."))
        OT=m.ObservabilityTracer; AM=m.AlertManager; SS=m.SessionStore; CD=m.CanaryDeployer
        ot=OT("test"); ot.trace("inference",150,"ok"); ot.trace("tool_exec",45,"error")
        summ=ot.summary(); r.append(TestResult("tracer",summ["total_spans"]==2,1,"Tracer records spans."))
        am=AM(); am.add_rule("error_rate",0.05,"gt"); am.add_rule("latency_ms",500,"gt")
        alerts=am.check({"error_rate":0.1,"latency_ms":200})
        r.append(TestResult("alerts",len(alerts)==1,1,f"Alert triggered for error_rate."))
        import tempfile; d=tempfile.mkdtemp(); ss=SS(d)
        ss.save("sess-1",[{"role":"user","content":"hello"}])
        loaded=ss.load("sess-1"); r.append(TestResult("session_store",len(loaded["messages"])==1,1,"Session persisted."))
        s_list=ss.list_sessions(); r.append(TestResult("session_list","sess-1" in s_list,1,"Session listed."))
        cd=CD(ot,am); history=cd.promote("v2.0",steps=3)
        r.append(TestResult("canary",len(history)==3,1,"Canary deployment works."))
        return r
    def rubric(self)->dict: return {"all_classes":0.05,"tracer":0.2,"alerts":0.2,"session_store":0.2,"session_list":0.15,"canary":0.2}
