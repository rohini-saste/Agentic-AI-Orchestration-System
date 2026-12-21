"""RAG Knowledge Base indexer and retriever (NVIDIA Embeddings + TF-IDF fallback).

Loads markdown documents from knowledge_base/, chunks them by section/paragraph,
indexes them in a numpy cosine-similarity vector store, and retrieves top-k
passages with source citations.
"""

from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.config import settings
from app.llm_client import llm_client
from app.schemas import RagSource

logger = logging.getLogger("factorymind.rag")

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


@dataclass
class DocumentChunk:
    """Single chunk from a knowledge base markdown document."""

    source: str
    text: str


class KnowledgeBaseRAG:
    """Hybrid vector index supporting NVIDIA NIM embeddings and local TF-IDF fallback."""

    def __init__(self, kb_dir: str | None = None) -> None:
        self.kb_dir = Path(kb_dir or settings.knowledge_base_dir)
        self.chunks: list[DocumentChunk] = []
        self._vocab: dict[str, int] = {}
        self._idf: np.ndarray | None = None
        self._tfidf_matrix: np.ndarray | None = None
        self._nim_matrix: np.ndarray | None = None
        self._index_mode: str = "OFFLINE"

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return _TOKEN_RE.findall(text.lower())

    def load_and_index_sync(self) -> None:
        """Load markdown files, chunk them, and build the local TF-IDF index."""
        self.chunks.clear()
        if not self.kb_dir.exists():
            logger.warning("Knowledge base directory %s does not exist", self.kb_dir)
            return

        for md_file in sorted(self.kb_dir.glob("*.md")):
            content = md_file.read_text(encoding="utf-8")
            sections = re.split(r"\n(?=## )", content.strip())
            for sec in sections:
                cleaned = sec.strip()
                if len(cleaned) >= 40:
                    self.chunks.append(DocumentChunk(source=md_file.name, text=cleaned))

        self._build_tfidf_index()
        logger.info("Indexed %d chunks from %s", len(self.chunks), self.kb_dir)

    async def build_nim_index_if_available(self) -> None:
        """Optionally upgrade vector index to NVIDIA NIM embeddings."""
        if not self.chunks:
            return
        texts = [c.text for c in self.chunks]
        matrix, mode = await llm_client.embed_texts(texts, input_type="passage")
        if matrix is not None and mode == "NVIDIA_NIM":
            self._nim_matrix = matrix
            self._index_mode = "NVIDIA_NIM"
            logger.info("RAG index upgraded to NVIDIA NIM embeddings (%s)", matrix.shape)
        else:
            self._index_mode = "OFFLINE"

    def _build_tfidf_index(self) -> None:
        if not self.chunks:
            return
        doc_tokens = [self._tokenize(c.text) for c in self.chunks]
        df: Counter[str] = Counter()
        for tokens in doc_tokens:
            df.update(set(tokens))

        self._vocab = {term: idx for idx, term in enumerate(sorted(df.keys()))}
        n_docs = len(self.chunks)
        n_terms = len(self._vocab)
        idf = np.zeros(n_terms, dtype=np.float32)
        for term, idx in self._vocab.items():
            idf[idx] = math.log((1.0 + n_docs) / (1.0 + df[term])) + 1.0
        self._idf = idf

        mat = np.zeros((n_docs, n_terms), dtype=np.float32)
        for row_idx, tokens in enumerate(doc_tokens):
            counts = Counter(tokens)
            total = max(len(tokens), 1)
            for term, cnt in counts.items():
                col_idx = self._vocab.get(term)
                if col_idx is not None:
                    mat[row_idx, col_idx] = (cnt / total) * idf[col_idx]

        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self._tfidf_matrix = mat / norms

    def _embed_query_tfidf(self, query: str) -> np.ndarray:
        assert self._idf is not None
        vec = np.zeros(len(self._vocab), dtype=np.float32)
        tokens = self._tokenize(query)
        if not tokens:
            return vec
        counts = Counter(tokens)
        total = len(tokens)
        for term, cnt in counts.items():
            col_idx = self._vocab.get(term)
            if col_idx is not None:
                vec[col_idx] = (cnt / total) * self._idf[col_idx]
        norm = float(np.linalg.norm(vec))
        return vec / norm if norm > 0 else vec

    async def query(self, query_text: str, top_k: int = 3) -> list[RagSource]:
        """Retrieve top-k relevant knowledge base passages with cosine similarity scores."""
        if not self.chunks:
            return []

        scores: np.ndarray | None = None
        if self._nim_matrix is not None:
            q_mat, mode = await llm_client.embed_texts([query_text], input_type="query")
            if q_mat is not None and mode == "NVIDIA_NIM":
                scores = self._nim_matrix @ q_mat[0]

        if scores is None:
            if self._tfidf_matrix is None:
                return []
            q_vec = self._embed_query_tfidf(query_text)
            scores = self._tfidf_matrix @ q_vec

        top_indices = np.argsort(scores)[::-1][:top_k]
        results: list[RagSource] = []
        for idx in top_indices:
            score = float(scores[idx])
            if score <= 0.01:
                continue
            chunk = self.chunks[int(idx)]
            excerpt = chunk.text.replace("\n", " ")[:240].strip()
            results.append(
                RagSource(
                    source=chunk.source,
                    score=round(score, 3),
                    excerpt=excerpt,
                )
            )
        return results
