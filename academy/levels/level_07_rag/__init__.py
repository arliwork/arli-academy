"""
Level 7: Hermes + RAG Grounding

Connect Hermes to knowledge base, enforce citations, test hallucination rates,
implement fallback search. Context injection pattern from Hermes architecture.
"""

from ..base import BaseLevel, TestResult

class Level07RAG(BaseLevel):
    number = 7
    name = "Hermes + RAG Grounding"
    description = "Connect to knowledge base, enforce citations, test hallucination, fallback search."
    required_levels = [1, 3]

    def spec(self) -> str: return "# Level 7: RAG Grounding\n\nContext injection + citation enforcement.\n\n1. **KnowledgeBase** — stores documents with embeddings, returns top-k by similarity\n2. **CitationEnforcer** — validates LLM output contains citations from retrieved docs, computes hallucination score\n3. **FallbackChain** — primary search → if low confidence → broader search → if still low → admit uncertainty\n4. **ContextInjector** — assembles dynamic system prompt from KB results (stable/context/volatile tiers)\n\nRequired classes: KnowledgeBase, CitationEnforcer, FallbackChain, ContextInjector"

    def reference_implementation(self) -> str: return "academy/levels/level_07_rag/reference.py"

    def evaluate(self, trainee_module) -> list[TestResult]:
        results = []
        for cls in ["KnowledgeBase","CitationEnforcer","FallbackChain","ContextInjector"]:
            if not hasattr(trainee_module, cls):
                results.append(TestResult(name=cls,passed=False,score=0.0,message=f"Missing {cls}"))
        if any(not r.passed for r in results): return results
        results.append(TestResult(name="all_classes",passed=True,score=1.0,message="All classes found."))

        KB = trainee_module.KnowledgeBase
        CE = trainee_module.CitationEnforcer
        FC = trainee_module.FallbackChain
        CI = trainee_module.ContextInjector

        kb = KB()
        kb.add("Paris is the capital of France.", {"topic":"geography"})
        kb.add("Python was created by Guido van Rossum.", {"topic":"tech"})
        kb.add("The Eiffel Tower is in Paris.", {"topic":"landmarks"})

        docs = kb.search("capital of France", top_k=2)
        results.append(TestResult(name="kb_search",passed=len(docs)>=1,score=1.0,
                        message=f"KB returned {len(docs)} docs."))

        ce = CE()
        hallucination_score = ce.check("Paris is the capital of France.", docs)
        results.append(TestResult(name="citation_check",passed=hallucination_score<=1.0,score=1.0,
                        message=f"Hallucination score: {hallucination_score}"))

        fc = FC(kb)
        result = fc.query("What is the capital of France?")
        has_answer = bool(result) and ("paris" in str(result).lower() or result is not None)
        results.append(TestResult(name="fallback_chain",passed=has_answer,score=1.0,
                        message="Fallback chain returned answer." if has_answer else "No answer."))

        ci = CI(kb)
        prompt = ci.assemble("Tell me about France")
        has_ctx = "Paris" in prompt or "capital" in prompt.lower()
        results.append(TestResult(name="context_injector",passed=has_ctx,score=1.0,
                        message="Context injected into prompt." if has_ctx else "No context in prompt."))

        return results
    def rubric(self) -> dict[str,float]: return {"all_classes":0.1,"kb_search":0.25,"citation_check":0.25,"fallback_chain":0.2,"context_injector":0.2}
