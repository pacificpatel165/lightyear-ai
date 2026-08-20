"""
Builds the real data/chroma_db/ vector index from data/processed (Track F,
Concept 41; corpus_dir default moved from data/raw to data/processed in
Track H - see src/ingestion/loader.py's module docstring for why).

Extracted from retrieval_benchmark.py's private _ingest_fresh_corpus()
helper (Track C, Concept 21) so there's one real, reusable ingestion
entrypoint instead of duplicating the same 5 lines wherever a fresh index
is needed - retrieval_benchmark.py now imports build_index() from here.
The immediate reason this needed to exist: the Docker image (Concept 41)
bakes the corpus index in at build time, and reaching into another
script's private function from a Dockerfile RUN step would be worse than
just factoring the logic out properly.

Usage:
    uv run python -m src.ingestion.build_index
"""

from __future__ import annotations

import logging

from src.ingestion.chunker import chunk_documents
from src.ingestion.loader import load_documents
from src.retrieval import vector_store
from src.retrieval.embedder import embed_texts
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)


def build_index(corpus_dir: str = "data/processed") -> None:
    """Rebuilds the real data/chroma_db/ index from corpus_dir - resets
    any existing collection first."""
    vector_store.reset_collection()

    docs = load_documents(corpus_dir)
    records = chunk_documents(docs)
    embeddings = embed_texts([r["text"] for r in records])

    collection = vector_store.get_collection()
    vector_store.add_chunks(collection, records, embeddings)

    logger.info("Index build complete: %d chunk(s) from %d document(s)", len(records), len(docs))


def main() -> None:
    configure_logging()
    build_index()


if __name__ == "__main__":
    main()
