import json
from pathlib import Path
from typing import List, Dict, Any
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import WHO_DOCS_DIR
from src.schemas import RetrievedPassage


class WhoRetriever:
    """Retrieves WHO fact sheet passages with source URLs and relevance scores."""

    def __init__(self, docs_path: Path | None = None) -> None:
        self.docs_path = docs_path or (WHO_DOCS_DIR / "who_fact_sheets.json")
        self.documents: List[Dict[str, Any]] = []
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.doc_matrix = None
        self._load_and_index()

    def _load_and_index(self) -> None:
        if not self.docs_path.exists():
            raise FileNotFoundError(f"WHO corpus not found at {self.docs_path}")
        with open(self.docs_path, "r", encoding="utf-8") as f:
            self.documents = json.load(f)

        corpus_texts = [f"{d['title']} {d['content']}" for d in self.documents]
        if corpus_texts:
            self.doc_matrix = self.vectorizer.fit_transform(corpus_texts)

    def retrieve(self, query: str, top_k: int = 3) -> List[RetrievedPassage]:
        """Return top_k WHO passages ranked by cosine similarity."""
        if not self.documents or self.doc_matrix is None:
            return []

        query_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self.doc_matrix).flatten()

        ranked_indices = scores.argsort()[::-1][:top_k]
        results: List[RetrievedPassage] = []
        for idx in ranked_indices:
            score = float(scores[idx])
            if score <= 0.0:
                continue
            doc = self.documents[int(idx)]
            results.append(
                RetrievedPassage(
                    doc_id=doc["doc_id"],
                    title=doc["title"],
                    source_url=doc["source_url"],
                    content=doc["content"],
                    relevance_score=round(min(max(score, 0.0), 1.0), 4),
                )
            )
        return results

