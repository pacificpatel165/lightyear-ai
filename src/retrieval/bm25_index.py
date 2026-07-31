"""
BM25 lexical index (Track C, Concept 19).

Sparse, exact-term ranking to complement retriever.py's dense vector
search. Built fresh from whatever chunks are currently stored in the Chroma
collection on every call - a deliberate simplicity tradeoff: fine for a
corpus this small (rebuilding is milliseconds), would need a persisted/
cached index at real scale. See docs/decisions.md.
"""

from __future__ import annotations

import logging
import re

from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)


def _tokenize(text: str) -> list[str]:
    """
    Lowercase, alphanumeric-only tokenization via regex.

    A plain whitespace split (`text.lower().split()`) leaves sentence-final
    punctuation attached to the last word of every sentence/question - a
    query token like "sun?" then never matches a document token like "sun."
    or "sun,", silently dropping the most important word in a short
    question from BM25 scoring entirely. Not real NLP tokenization (e.g.
    "Moon's" -> ["moon", "s"]) - an acceptable simplification for this
    small, clean corpus; see docs/decisions.md.
    """
    return re.findall(r"[a-z0-9]+", text.lower())


def build_bm25_index(collection) -> tuple[BM25Okapi, list[str]]:
    """
    Fetches every chunk currently stored in `collection` and builds a BM25
    index over them. Returns (bm25_index, chunk_ids) - chunk_ids[i]
    corresponds to the i-th document BM25Okapi was built from, since
    BM25Okapi itself only knows about token lists, not chunk ids.
    """
    stored = collection.get(include=["documents"])
    chunk_ids = stored["ids"]
    chunk_texts = stored["documents"]

    logger.info("Building BM25 index over %d chunk(s)", len(chunk_texts))
    tokenized_corpus = [_tokenize(text) for text in chunk_texts]
    bm25 = BM25Okapi(tokenized_corpus)

    return bm25, chunk_ids


def bm25_rank(collection, query: str, top_n: int = 10) -> list[str]:
    """Returns the top_n chunk_ids ranked by BM25 score, highest first."""
    bm25, chunk_ids = build_bm25_index(collection)
    scores = bm25.get_scores(_tokenize(query))

    ranked = sorted(zip(chunk_ids, scores), key=lambda pair: pair[1], reverse=True)
    top_ids = [chunk_id for chunk_id, _score in ranked[:top_n]]
    logger.info("BM25 top %d chunk(s) for %r: %s", top_n, query, top_ids)
    return top_ids
