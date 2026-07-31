"""
Retrieval (Track S Concept 6, Track C Concept 19).

retrieve() is the original naive top-k cosine retriever from the spike -
pure vector similarity only, kept as-is (still covered by
tests/test_retrieval.py). hybrid_retrieve() is the Track C, Concept 19
addition: fuses that same vector search with BM25 lexical search, so an
exact term/number a chunk contains (which vector similarity can blur) has a
second path to surface it. Concept 21 runs both against the full
docs/eval-questions.md sweep to decide whether hybrid becomes the default
used by spike_generate.py/spike_eval.py.
"""

from __future__ import annotations

import logging

from src.retrieval.bm25_index import bm25_rank
from src.retrieval.embedder import embed_texts
from src.retrieval.vector_store import get_collection

logger = logging.getLogger(__name__)

# Standard damping constant from the RRF literature - large enough that a
# handful of rank positions barely change the score, so fusion is driven by
# "did this chunk rank well at all" rather than being overly sensitive to
# rank 1 vs rank 2.
_RRF_K = 60


def retrieve(query: str, top_k: int = 3) -> list[dict]:
    """
    Embed `query` and return the top_k closest chunks from the spike
    collection, each as {"chunk_id", "doc_id", "text", "distance"}.

    Lower distance = more similar (this collection uses cosine distance,
    so 0.0 means the vectors point in the exact same direction).
    """
    logger.info("Retrieving top %d chunk(s) for query: %r", top_k, query)

    collection = get_collection()

    query_embedding = embed_texts([query])[0]
    logger.info("Query embedded -> vector of length %d", len(query_embedding))

    results = collection.query(query_embeddings=[query_embedding], n_results=top_k)

    ids = results["ids"][0]
    docs = results["documents"][0]
    metas = results["metadatas"][0]
    dists = results["distances"][0]

    hits = []
    for chunk_id, text, meta, distance in zip(ids, docs, metas, dists):
        hits.append(
            {
                "chunk_id": chunk_id,
                "doc_id": meta["doc_id"],
                "text": text,
                "distance": distance,
            }
        )
        logger.info(
            "  hit: %-22s doc=%-18s distance=%.4f  %.55s...",
            chunk_id, meta["doc_id"], distance, text.replace("\n", " "),
        )

    return hits


def hybrid_retrieve(query: str, top_k: int = 3, candidate_n: int = 10) -> list[dict]:
    """
    Combines dense vector search and sparse BM25 lexical search via
    Reciprocal Rank Fusion (RRF): each method independently ranks its own
    top `candidate_n` chunks, then every chunk's final score is the sum of
    1/(_RRF_K + rank) across whichever method(s) it appeared in. A chunk
    that ranks well in either method (or both) rises to the top.

    RRF over a weighted score blend because cosine distance and BM25 scores
    live on incompatible scales (bounded 0-2 vs unbounded, corpus-dependent)
    - RRF only needs each method's rank order, not a normalized score, so
    there is nothing to calibrate.
    """
    logger.info("Hybrid retrieval for query: %r (top_k=%d, candidate_n=%d)", query, top_k, candidate_n)

    collection = get_collection()

    query_embedding = embed_texts([query])[0]
    vector_results = collection.query(query_embeddings=[query_embedding], n_results=candidate_n)
    vector_ranked_ids = vector_results["ids"][0]
    logger.info("  vector candidates: %s", vector_ranked_ids)

    bm25_ranked_ids = bm25_rank(collection, query, top_n=candidate_n)

    rrf_scores: dict[str, float] = {}
    for rank, chunk_id in enumerate(vector_ranked_ids, start=1):
        rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + 1.0 / (_RRF_K + rank)
    for rank, chunk_id in enumerate(bm25_ranked_ids, start=1):
        rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + 1.0 / (_RRF_K + rank)

    fused_ids = sorted(rrf_scores, key=lambda cid: rrf_scores[cid], reverse=True)[:top_k]

    fetched = collection.get(ids=fused_ids, include=["documents", "metadatas"])
    by_id = {
        chunk_id: {"text": text, "doc_id": meta["doc_id"]}
        for chunk_id, text, meta in zip(fetched["ids"], fetched["documents"], fetched["metadatas"])
    }

    hits = []
    for chunk_id in fused_ids:
        info = by_id[chunk_id]
        hits.append(
            {
                "chunk_id": chunk_id,
                "doc_id": info["doc_id"],
                "text": info["text"],
                "rrf_score": rrf_scores[chunk_id],
            }
        )
        logger.info(
            "  hybrid hit: %-22s doc=%-18s rrf_score=%.5f",
            chunk_id, info["doc_id"], rrf_scores[chunk_id],
        )

    return hits
