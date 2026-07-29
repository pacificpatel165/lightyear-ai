"""
Track S, Concept 5 — builds the vector index still used by
spike_query/spike_generate/spike_eval for retrieval/generation testing.

Usage (from repo root):
    uv run python -m src.retrieval.spike_index

Loads the 5 sample docs (still SAMPLE_DOCS, not yet loader.py — Track C
is where retrieval gets rebuilt for real) and chunks them using the
now-upgraded sentence-aware chunker (Track B, Concept 11). Rerunning this
resets and rebuilds the collection each time, so it's safe to run
repeatedly while iterating.
"""

import logging

from src.ingestion.chunker import chunk_documents
from src.ingestion.sample_data import SAMPLE_DOCS
from src.retrieval.embedder import embed_texts
from src.retrieval.vector_store import add_chunks, get_collection, reset_collection
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)


def main() -> None:
    configure_logging()

    reset_collection()
    collection = get_collection()

    records = chunk_documents(SAMPLE_DOCS)
    texts = [r["text"] for r in records]

    embeddings = embed_texts(texts)

    add_chunks(collection, records, embeddings)
    logger.info("Spike index build complete.")


if __name__ == "__main__":
    main()
