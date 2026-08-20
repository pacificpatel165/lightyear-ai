"""
Chroma vector store wrapper (Track S, Concept 5).

Persistent client so the index survives between runs (data lands in
data/chroma_db/, already gitignored - moved under data/ in Track G,
Concept 51 to sit alongside the raw corpus it's built from, rather than as
a separate top-level folder). One collection for the whole spike corpus.
"""

from __future__ import annotations

import logging
import os

# Chroma phones home anonymous usage telemetry by default, and reads whether
# to do so from this env var at import time — must be set BEFORE `import
# chromadb` runs, a Settings(anonymized_telemetry=False) passed to the client
# later is too late in this version and gets ignored. Without this, every
# run prints a harmless but noisy "Failed to send telemetry event" (a
# version mismatch between chromadb's telemetry client and posthog).
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

import chromadb  # noqa: E402  (must come after the env var is set, see above)

logger = logging.getLogger(__name__)

_DB_PATH = "data/chroma_db"
_COLLECTION_NAME = "lightyear_spike"


def _client() -> chromadb.PersistentClient:
    return chromadb.PersistentClient(path=_DB_PATH)


def get_collection():
    client = _client()
    # cosine similarity, since that's what the retrieval concept (Track C)
    # will explain and rely on
    collection = client.get_or_create_collection(
        name=_COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
    )
    logger.info(
        "Opened collection %r at %s (%d chunks currently stored)",
        _COLLECTION_NAME,
        _DB_PATH,
        collection.count(),
    )
    return collection


def add_chunks(collection, records: list[dict], embeddings: list[list[float]]) -> None:
    """
    records: [{"chunk_id": ..., "doc_id": ..., "text": ...}, ...]
    embeddings: one vector per record, same order.
    """
    logger.info("Adding %d chunks to collection %r", len(records), _COLLECTION_NAME)
    collection.add(
        ids=[r["chunk_id"] for r in records],
        documents=[r["text"] for r in records],
        embeddings=embeddings,
        metadatas=[{"doc_id": r["doc_id"]} for r in records],
    )
    logger.info("Collection now holds %d chunks total", collection.count())


def reset_collection() -> None:
    """Delete the spike collection so you can rebuild it from scratch."""
    client = _client()
    try:
        client.delete_collection(_COLLECTION_NAME)
        logger.info("Deleted existing collection %r", _COLLECTION_NAME)
    except ValueError:
        logger.info("No existing collection %r to delete (first run)", _COLLECTION_NAME)
