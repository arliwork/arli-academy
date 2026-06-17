"""Level 7 — Reference: RAG Grounding"""
import math

class KnowledgeBase:
    def __init__(self):
        self._docs: list[dict] = []
    def add(self, text: str, metadata: dict) -> None:
        self._docs.append({"text": text, "metadata": metadata, "embedding": self._dummy_embed(text)})
    def search(self, query: str, top_k: int = 3) -> list[dict]:
        q_emb = self._dummy_embed(query)
        scored = []
        for d in self._docs:
            score = sum(a*b for a,b in zip(q_emb, d["embedding"])) / (math.sqrt(sum(x*x for x in q_emb))*math.sqrt(sum(y*y for y in d["embedding"]))+1e-9)
            scored.append({"text": d["text"], "metadata": d["metadata"], "score": max(0, score)})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]
    @staticmethod
    def _dummy_embed(text: str) -> list[float]:
        h = hash(text) % 10000
        return [(h>>i & 0xFF)/255.0 for i in range(0,128,1)]

class CitationEnforcer:
    def check(self, answer: str, retrieved_docs: list[dict]) -> float:
        if not retrieved_docs: return 1.0
        answer_lower = answer.lower()
        supported = sum(1 for d in retrieved_docs if any(w in answer_lower for w in d["text"].lower().split()[:5]))
        return 1.0 - (supported / len(retrieved_docs))

class FallbackChain:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
    def query(self, question: str) -> str:
        docs = self.kb.search(question, top_k=3)
        if docs and docs[0]["score"] > 0.3:
            return docs[0]["text"]
        return "I couldn't find a reliable answer."

class ContextInjector:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
    def assemble(self, user_query: str) -> str:
        docs = self.kb.search(user_query, top_k=3)
        ctx = "\n".join(f"[DOC {i+1}] {d['text']}" for i,d in enumerate(docs))
        return f"Context:\n{ctx}\n\nUser query: {user_query}"
