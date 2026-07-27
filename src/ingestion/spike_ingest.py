"""
Track S, Concept 4 — run this to see the naive ingestion step work.

Usage (from repo root, with the venv active):
    python -m src.ingestion.spike_ingest

This just loads the 5 sample docs, chunks them, and prints the result so
you can eyeball it. No test suite yet, by design (see docs/learning-plan.md,
Track S, Concept 8) — that discipline starts in Track B.
"""

from src.ingestion.chunker import chunk_documents
from src.ingestion.sample_data import SAMPLE_DOCS


def main() -> None:
    records = chunk_documents(SAMPLE_DOCS, chunk_size=200, overlap=0)

    print(f"Loaded {len(SAMPLE_DOCS)} documents -> {len(records)} chunks\n")
    for r in records:
        preview = r["text"][:60].replace("\n", " ")
        print(f"[{r['chunk_id']}] ({len(r['text'])} chars) {preview}...")


if __name__ == "__main__":
    main()
