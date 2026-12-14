from src.config import CREWAI_ENABLED
from src.krr.knowledge_base import HealthKnowledgeGraph
from src.rag.retriever import WhoRetriever
from src.schemas import ResearchOutput

try:
    from crewai import Agent as CrewAgent, Task as CrewTask, Crew
    _CREWAI_AVAILABLE = True
except Exception:
    _CREWAI_AVAILABLE = False


class ResearchAgent:
    """Child Agent 1: Combines WHO RAG retrieval with symbolic KRR inference."""

    def __init__(
        self,
        retriever: WhoRetriever | None = None,
        kb: HealthKnowledgeGraph | None = None,
    ) -> None:
        self.retriever = retriever or WhoRetriever()
        self.kb = kb or HealthKnowledgeGraph()

    def run(self, query: str, top_k: int = 3) -> ResearchOutput:
        if CREWAI_ENABLED and _CREWAI_AVAILABLE:
            try:
                _researcher = CrewAgent(
                    role="WHO Health Researcher",
                    goal="Retrieve WHO-grounded passages and apply KRR inference",
                    backstory="You ground every claim in WHO fact sheets.",
                    verbose=False,
                    allow_delegation=False,
                )
                # CrewAI agent metadata initialized; execute deterministic RAG + KRR core
            except Exception:
                pass
        passages = self.retriever.retrieve(query, top_k=top_k)
        inference = self.kb.infer(query)

        # If RAG found passages for diseases not explicitly named in query, also infer over top passage title
        if not inference.matched_diseases and passages:
            combined_text = f"{query} {passages[0].title}"
            inference = self.kb.infer(combined_text)

        avg_rel = (
            round(sum(p.relevance_score for p in passages) / len(passages), 4)
            if passages
            else 0.0
        )

        return ResearchOutput(
            query=query,
            passages=passages,
            knowledge_inference=inference,
            avg_relevance=avg_rel,
            needs_clarification=False,
        )

