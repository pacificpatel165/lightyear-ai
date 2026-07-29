"""
Spike-only chunker (Track S, Concept 4).

Deliberately the crudest possible chunking strategy: slice on fixed
character counts, no regard for sentence/paragraph boundaries. This is the
naive baseline Track B (Concept 11) replaces with a real chunking strategy
chosen against docs/eval-questions.md, not eyeballed.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def chunk_text(text: str, chunk_size: int = 200, overlap: int = 0) -> list[str]:
    """
    Split `text` into fixed-size character chunks.

    Naive on purpose: doesn't respect word or sentence boundaries, so a
    chunk can end mid-word. Track B replaces this with real chunking logic.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and < chunk_size")

    chunks = []
    start = 0
    step = chunk_size - overlap
    while start < len(text):
        chunks.append(text[start : start + chunk_size])
        start += step
    return chunks


def chunk_documents(
    docs: list[dict], chunk_size: int = 200, overlap: int = 0
) -> list[dict]:
    """
    Chunk a list of {"id": ..., "text": ...} docs into
    {"doc_id": ..., "chunk_id": ..., "text": ...} records.
    """
    logger.info(
        "Chunking %d documents (chunk_size=%d, overlap=%d)",
        len(docs), chunk_size, overlap,
    )
    records = []
    for doc in docs:
        pieces = chunk_text(doc["text"], chunk_size=chunk_size, overlap=overlap)
        logger.info("  %s (%d chars) -> %d chunk(s)", doc["id"], len(doc["text"]), len(pieces))
        for i, piece in enumerate(pieces):
            records.append(
                {
                    "doc_id": doc["id"],
                    "chunk_id": f"{doc['id']}-{i}",
                    "text": piece.strip(),
                }
            )
    logger.info("Chunking complete: %d chunks total", len(records))
    return records
