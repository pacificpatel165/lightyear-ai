"""
Track S, Concept 4 — historical spike artifact, kept for reference.

Usage (from repo root):
    uv run python -m src.ingestion.spike_ingest

Still uses the spike's hardcoded SAMPLE_DOCS (superseded by
src/ingestion/loader.py in Track B, Concept 10) — this script just
demonstrates the original naive ingestion step. chunker.py itself has
since been upgraded to real sentence-aware chunking (Concept 11), so the
chunk boundaries shown here now look better than they did during Track S,
even though the data source is still the old hardcoded list.
"""

import logging

from src.ingestion.chunker import chunk_documents
from src.ingestion.sample_data import SAMPLE_DOCS
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)


def main() -> None:
    configure_logging()
    logger.info("Loaded %d sample documents", len(SAMPLE_DOCS))

    records = chunk_documents(SAMPLE_DOCS)

    for r in records:
        preview = r["text"][:60].replace("\n", " ")
        logger.info("[%s] (%d chars) %s...", r["chunk_id"], len(r["text"]), preview)


if __name__ == "__main__":
    main()
