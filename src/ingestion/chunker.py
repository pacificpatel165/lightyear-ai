"""
Sentence-boundary-aware chunker (Track B, Concept 11).

Replaces the spike's fixed-size character chunker (which cut mid-word/
mid-sentence). Groups whole sentences up to a target character budget,
with a small sentence overlap between consecutive chunks so context isn't
lost at boundaries. Deliberately NOT semantic or hierarchical chunking —
overkill for this corpus's size; see docs/decisions.md for the tradeoff.
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

# Splits after a sentence-ending punctuation mark followed by whitespace.
# Simple on purpose — good enough for clean, short prose like this corpus;
# would need real sentence-tokenization (e.g. nltk) for messier text with
# abbreviations, decimals, etc.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]


def chunk_text(text: str, target_chars: int = 400, overlap_sentences: int = 1) -> list[str]:
    """
    Group whole sentences into chunks up to ~target_chars each. Never cuts
    mid-sentence. `overlap_sentences` repeats the last N sentences of a
    chunk at the start of the next one, so a fact split across a chunk
    boundary still has some surrounding context on both sides.
    """
    sentences = split_sentences(text)
    if not sentences:
        return []

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        sentence_len = len(sentence) + 1  # +1 for the joining space

        if current and current_len + sentence_len > target_chars:
            chunks.append(" ".join(current))
            current = current[-overlap_sentences:] if overlap_sentences else []
            current_len = sum(len(s) + 1 for s in current)

        current.append(sentence)
        current_len += sentence_len

    if current:
        chunks.append(" ".join(current))

    return chunks


def chunk_documents(
    docs: list[dict], target_chars: int = 400, overlap_sentences: int = 1
) -> list[dict]:
    """
    Chunk a list of {"id": ..., "text": ...} docs into
    {"doc_id": ..., "chunk_id": ..., "text": ...} records.
    """
    logger.info(
        "Chunking %d documents (target_chars=%d, overlap_sentences=%d)",
        len(docs),
        target_chars,
        overlap_sentences,
    )
    records = []
    for doc in docs:
        pieces = chunk_text(
            doc["text"], target_chars=target_chars, overlap_sentences=overlap_sentences
        )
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
