"""
Cross-encoder reranking (Track C, Concept 20).

Second-stage precision re-scoring on top of hybrid_retrieve()'s candidate
set. Unlike embeddings (a bi-encoder: query and document each encoded
separately, then compared via cosine similarity), a cross-encoder jointly
encodes the query and each candidate document together through one
transformer pass, producing a single relevance score per pair - slower per
comparison, but able to model interactions between query and document that
get lost when each is compressed into an independent vector. Only ever run
on the small candidate set hybrid_retrieve() already narrowed down, never
the whole corpus. Free and local (via sentence-transformers' CrossEncoder,
no new dependency) - not the paid reranker the original roadmap assumed
away; see docs/decisions.md.
"""

from __future__ import annotations

import logging

from sentence_transformers import CrossEncoder

logger = logging.getLogger(__name__)

_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
_model: CrossEncoder | None = None


def get_reranker() -> CrossEncoder:
    """Lazily load the cross-encoder once per process (first call downloads it)."""
    global _model
    if _model is None:
        logger.info("Loading reranker model %r (first call only)...", _MODEL_NAME)
        _model = CrossEncoder(_MODEL_NAME)
        logger.info("Reranker loaded.")
    else:
        logger.debug("Reusing already-loaded reranker %r", _MODEL_NAME)
    return _model


def rerank(query: str, candidates: list[dict], top_k: int = 3) -> list[dict]:
    """
    Re-scores `candidates` (each needing at least a "text" key) against
    `query` using the cross-encoder, and returns the top_k reordered by that
    score, highest first. Each returned dict gets a "rerank_score" key added.
    """
    if not candidates:
        return []

    model = get_reranker()
    pairs = [(query, c["text"]) for c in candidates]
    logger.info("Reranking %d candidate(s) for query: %r", len(candidates), query)
    scores = model.predict(pairs)

    scored = list(zip(candidates, scores))
    scored.sort(key=lambda pair: pair[1], reverse=True)

    results = []
    for candidate, score in scored[:top_k]:
        result = {**candidate, "rerank_score": float(score)}
        results.append(result)
        logger.info(
            "  rerank hit: %-22s doc=%-18s rerank_score=%.4f",
            result.get("chunk_id", "?"),
            result.get("doc_id", "?"),
            score,
        )

    return results
