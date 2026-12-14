import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import EMBEDDING_MODEL, USE_LOCAL_TFIDF_FALLBACK, VECTOR_DB_DIR, WHO_DOCS_DIR
from src.schemas import RetrievedPassage


class WhoRetriever:
    """Hybrid WHO retriever combining TF-IDF with optional ChromaDB semantic vector search."""

    def __init__(self, docs_path: Path | None = None, use_semantic: bool | None = None) -> None:
        self.docs_path = docs_path or (WHO_DOCS_DIR / "who_fact_sheets.json")
        self.documents: List[Dict[str, Any]] = []
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.doc_matrix = None
        self._collection = None
        self._embedder = None
        if use_semantic is None:
            use_semantic = os.getenv("DISABLE_SEMANTIC_RAG", "false").lower() != "true"
        self.use_semantic = use_semantic
        self._load_and_index()

    def _init_semantic_index(self) -> None:
        """Initialize persistent ChromaDB + SentenceTransformer index if available."""
        if not self.use_semantic or not self.documents:
            return
        try:
            import chromadb
            from sentence_transformers import SentenceTransformer

            VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(path=str(VECTOR_DB_DIR))
            self._embedder = SentenceTransformer(EMBEDDING_MODEL, local_files_only=False)
            collection = client.get_or_create_collection(name="who_fact_sheets")
            if collection.count() != len(self.documents):
                existing = collection.get()
                if existing and existing.get("ids"):
                    collection.delete(ids=existing["ids"])
                texts = [f"{d['title']}. {d['content']}" for d in self.documents]
                embeddings = self._embedder.encode(texts, normalize_embeddings=True).tolist()
                collection.add(
                    ids=[d["doc_id"] for d in self.documents],
                    documents=texts,
                    embeddings=embeddings,
                    metadatas=[{"title": d["title"], "source_url": d["source_url"]} for d in self.documents],
                )
            self._collection = collection
        except Exception:
            # Fall back cleanly to TF-IDF if semantic dependencies or model download are unavailable.
            self._collection = None
            self._embedder = None

    def _load_and_index(self) -> None:
        if not self.docs_path.exists():
            raise FileNotFoundError(f"WHO corpus not found at {self.docs_path}")
        with open(self.docs_path, "r", encoding="utf-8") as f:
            self.documents = json.load(f)

        corpus_texts = [f"{d['title']} {d['content']}" for d in self.documents]
        if corpus_texts:
            self.doc_matrix = self.vectorizer.fit_transform(corpus_texts)

        if not USE_LOCAL_TFIDF_FALLBACK or self.use_semantic:
            self._init_semantic_index()

    def _semantic_scores(self, query: str) -> Dict[str, float]:
        if self._collection is None or self._embedder is None:
            return {}
        try:
            q_emb = self._embedder.encode([query], normalize_embeddings=True).tolist()
            res = self._collection.query(query_embeddings=q_emb, n_results=min(len(self.documents), 8))
            ids = res.get("ids", [[]])[0]
            distances = res.get("distances", [[]])[0]
            scores: Dict[str, float] = {}
            for doc_id, dist in zip(ids, distances):
                # Chroma L2 distance on normalized vectors: cosine_sim = 1 - dist / 2
                sim = max(0.0, min(1.0, 1.0 - float(dist) / 2.0))
                scores[doc_id] = sim
            return scores
        except Exception:
            return {}

    def retrieve(self, query: str, top_k: int = 3) -> List[RetrievedPassage]:
        """Return top_k WHO passages ranked by hybrid TF-IDF + semantic similarity."""
        if not self.documents or self.doc_matrix is None:
            return []

        query_vec = self.vectorizer.transform([query])
        tfidf_scores = cosine_similarity(query_vec, self.doc_matrix).flatten()
        sem_scores = self._semantic_scores(query)

        scored: List[tuple[int, float]] = []
        for idx, doc in enumerate(self.documents):
            t_score = float(tfidf_scores[idx])
            s_score = sem_scores.get(doc["doc_id"], 0.0)
            combined = (0.55 * t_score + 0.45 * s_score) if sem_scores else t_score
            if combined > 0.0:
                scored.append((idx, combined))

        scored.sort(key=lambda x: x[1], reverse=True)
        results: List[RetrievedPassage] = []
        for idx, score in scored[:top_k]:
            doc = self.documents[idx]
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
