"""Level 8: Evaluation Harness"""
from ..base import BaseLevel, TestResult
class Level08Eval(BaseLevel):
    number=8; name="Hermes Evaluation Harness"
    description="Automated tests for tool accuracy, instruction following, latency, regression testing."
    required_levels=[2]
    def spec(self)->str: return "Level 8: Build EvalHarness + RegressionTester. See reference.py."
    def reference_implementation(self)->str: return "academy/levels/level_08_eval/reference.py"
    def evaluate(self, m)->list[TestResult]:
        r=[]
        EH=getattr(m,"EvalHarness",None); RT=getattr(m,"RegressionTester",None)
        if not EH: r.append(TestResult("class",False,0,"Missing EvalHarness")); return r
        r.append(TestResult("class_eh",True,1,"EvalHarness found."))
        if not RT: r.append(TestResult("class_rt",False,0,"Missing RegressionTester")); return r
        r.append(TestResult("class_rt",True,1,"RegressionTester found."))
        EC=getattr(m,"EvalCase",None)
        if EC:
            eh=EH(); eh.add_case(EC("test1","hello","search",{"q":"x"}))
            class MA: run=lambda s,p: "used search tool"
            results=eh.run(MA())
            r.append(TestResult("eval_runs",len(results)==1,1,f"{len(results)} results"))
        else: r.append(TestResult("eval_runs",False,0,"Missing EvalCase"))
        return r
    def rubric(self)->dict: return {"class_eh":0.25,"class_rt":0.25,"eval_runs":0.5}
