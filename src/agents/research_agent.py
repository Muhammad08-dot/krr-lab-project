import difflib
import json
from pathlib import Path
from typing import Dict, List, Optional
from src.config import CREWAI_ENABLED, DATA_DIR
from src.krr.knowledge_base import HealthKnowledgeGraph
from src.progress import ProgressTracker
from src.rag.retriever import WhoRetriever
from src.schemas import MedicineItem, MedicineOverviewItem, ResearchOutput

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
        self.medicine_db_path = DATA_DIR / "medicine_info.json"
        self._medicine_db: List[Dict] = self._load_medicine_db()

    def _load_medicine_db(self) -> List[Dict]:
        if not self.medicine_db_path.exists():
            return []
        with open(self.medicine_db_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def lookup_medicines(
        self,
        medicines: List[MedicineItem],
        tracker: Optional[ProgressTracker] = None,
    ) -> List[MedicineOverviewItem]:
        """Match confirmed medicines against data/medicine_info.json by generic or brand alias."""
        if tracker is not None:
            tracker.update("medicine_schedule", "Research Agent", "active", f"Looking up {len(medicines)} medicine(s)")

        results: List[MedicineOverviewItem] = []
        alias_map: Dict[str, Dict] = {}
        for entry in self._medicine_db:
            alias_map[entry["generic_name"].lower()] = entry
            for alias in entry.get("brand_aliases", []):
                alias_map[alias.lower()] = entry

        all_keys = list(alias_map.keys())
        for med in medicines:
            raw_name = med.name.strip()
            if not raw_name:
                continue
            key = raw_name.lower()
            matched_entry = alias_map.get(key)
            if matched_entry is None:
                # Substring or fuzzy match
                for k, entry in alias_map.items():
                    if k in key or key in k:
                        matched_entry = entry
                        break
            if matched_entry is None and all_keys:
                close = difflib.get_close_matches(key, all_keys, n=1, cutoff=0.75)
                if close:
                    matched_entry = alias_map[close[0]]

            if matched_entry:
                results.append(
                    MedicineOverviewItem(
                        name=raw_name,
                        generic_name=matched_entry["generic_name"],
                        drug_class=matched_entry["drug_class"],
                        general_use=matched_entry["general_use"],
                        precautions=matched_entry["precautions"],
                        source_name=matched_entry["source_name"],
                        source_url=matched_entry["source_url"],
                        found=True,
                    )
                )
            else:
                results.append(
                    MedicineOverviewItem(
                        name=raw_name,
                        found=False,
                        general_use="No verified overview available - ask your doctor or pharmacist.",
                    )
                )
        return results

    def run(
        self,
        query: str,
        top_k: int = 3,
        tracker: Optional[ProgressTracker] = None,
    ) -> ResearchOutput:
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
        if tracker is not None:
            rules = ", ".join(r.rule_id for r in inference.reasoning_trace) or "none"
            tracker.update(
                "research",
                "Research Agent",
                "active",
                f"TF-IDF/Vector top={avg_rel:.2f} ({len(passages)} docs) | KRR rules: {rules}",
                loop_count=tracker.retry_count,
            )

        return ResearchOutput(
            query=query,
            passages=passages,
            knowledge_inference=inference,
            avg_relevance=avg_rel,
            needs_clarification=False,
        )

