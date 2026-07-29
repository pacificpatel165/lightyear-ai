"""
Track S, Concept 4 — run this to see the naive ingestion step work.

Usage (from repo root):
    uv run python -m src.ingestion.spike_ingest

This just loads the 5 sample docs, chunks them, and logs the result so
you can see the flow. No test suite yet, by design (see docs/learning-plan.md,
Track S, Concept 8) — that discipline starts in Track B.
"""

import logging

from src.ingestion.chunker import chunk_documents
from src.ingestion.sample_data import SAMPLE_DOCS
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)


def main() -> None:
    configure_logging()
    logger.info("Loaded %d sample documents", len(SAMPLE_DOCS))

    records = chunk_documents(SAMPLE_DOCS, chunk_size=200, overlap=0)

    for r in records:
        preview = r["text"][:60].replace("\n", " ")
        logger.info("[%s] (%d chars) %s...", r["chunk_id"], len(r["text"]), preview)


if __name__ == "__main__":
    main()
