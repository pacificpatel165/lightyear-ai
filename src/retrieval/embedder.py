"""
Local embedding model wrapper (Track S, Concept 5).

Uses sentence-transformers so embedding runs entirely on your CPU, no API
call, no cost. all-MiniLM-L6-v2 is small (~80MB) and fast enough for this
hardware — see docs/decisions.md for why this model specifically.
"""

from __future__ import annotations

from sentence_transformers import SentenceTransformer

_MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    """Lazily load the model once per process (first call downloads it)."""
    global _model
    if _model is None:
        _model = SentenceTransformer(_MODEL_NAME)
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of strings, returning one vector per string."""
    model = get_model()
    embeddings = model.encode(texts, convert_to_numpy=True)
    return embeddings.tolist()
