"""
Local embedding model wrapper (Track S, Concept 5).

Uses sentence-transformers so embedding runs entirely on your CPU, no API
call, no cost. all-MiniLM-L6-v2 is small (~80MB) and fast enough for this
hardware — see docs/decisions.md for why this model specifically.
"""

from __future__ import annotations

import logging

from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

_MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    """Lazily load the model once per process (first call downloads it)."""
    global _model
    if _model is None:
        logger.info("Loading embedding model %r (first call only)...", _MODEL_NAME)
        _model = SentenceTransformer(_MODEL_NAME)
        logger.info("Model loaded.")
    else:
        logger.debug("Reusing already-loaded model %r", _MODEL_NAME)
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of strings, returning one vector per string."""
    model = get_model()
    logger.info("Embedding %d text(s)...", len(texts))
    embeddings = model.encode(texts, convert_to_numpy=True)
    logger.info(
        "Done: %d vector(s) of length %d each", len(embeddings), len(embeddings[0])
    )
    return embeddings.tolist()
