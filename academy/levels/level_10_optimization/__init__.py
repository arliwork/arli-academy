"""Level 10: Optimization"""
from ..base import BaseLevel, TestResult
class Level10Opt(BaseLevel):
    number=10; name="Hermes Cost + Latency Optimization"
    description="KV caching, speculative decoding, model routing, token budgeting, cost-per-task analytics."
    required_levels=[1]
    def spec(self)->str: return "Level 10: TokenBudget + ModelRouter + CostTracker + KVCache."
    def reference_implementation(self)->str: return "academy/levels/level_10_optimization/reference.py"
    def evaluate(self, m)->list[TestResult]:
        r=[]
        for c in ["TokenBudget","ModelRouter","CostTracker","KVCache"]:
            if not hasattr(m,c): r.append(TestResult(c,False,0,f"Missing {c}"))
        if any(not x.passed for x in r): return r
        r.append(TestResult("all_classes",True,1,"All classes found."))
        TB=m.TokenBudget; MR=m.ModelRouter; CT=m.CostTracker; KV=m.KVCache
        tb=TB(10000)
        r.append(TestResult("budget_can_spend",tb.can_spend(5000),1,"Budget allows spend."))
        tb.spend(9000); r.append(TestResult("budget_exceeded",not tb.can_spend(2000),1,"Budget correctly exhausted."))
        mr=MR(); mr.register("cheap",1.0,100,0.5); mr.register("good",10.0,50,0.9); mr.register("best",50.0,30,1.0)
        choice=mr.route(0.8,tb); r.append(TestResult("model_routing",choice in ["good","best"],1,f"Routed to {choice}"))
        ct=CT(); ct.record("cheap",1000,0.001); ct.record("good",500,0.005)
        r.append(TestResult("cost_tracking",ct.total_cost>0,1,f"Total cost: {ct.total_cost}"))
        kv=KV(10); kv.set("k1","v1"); r.append(TestResult("kv_cache",kv.get("k1")=="v1",1,"KV cache works."))
        return r
    def rubric(self)->dict: return {"all_classes":0.1,"budget_can_spend":0.2,"budget_exceeded":0.2,"model_routing":0.2,"cost_tracking":0.15,"kv_cache":0.15}
