"""
Naive top-k cosine retrieval (Track S, Concept 6).

Deliberately naive: pure vector similarity only, no hybrid search (BM25),
no reranking. Track C (Concepts 17-21) replaces this with a hybrid
retriever and explains the theory (similarity search, why vector-only
search misses exact terms) properly.
"""

from __future__ import annotations

import logging

from src.retrieval.embedder import embed_texts
from src.retrieval.vector_store import get_collection

logger = logging.getLogger(__name__)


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
