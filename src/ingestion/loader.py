"""
Real document loader (Track B, Concept 10; corpus layout revised Track H).

Replaces the spike's hardcoded SAMPLE_DOCS (sample_data.py) with file-based
loading — content now lives in data files, not Python source, so adding a
document means dropping in a .txt file, not editing code.

Reads from data/processed/, not data/raw/ (Track H redesign): data/raw/
now holds original, unmodified source material in whatever format it
arrived in (.txt for the first 5 hand-written files, .pdf/.html for
sources added via src/ingestion/convert_pdf.py / convert_web.py) - it is
never read directly by the app. data/processed/ holds only clean, uniform
.txt, one file per source, either hand-written directly (when there's no
separate "raw" form to begin with) or produced by a converter script. This
function's job stays exactly what it always was: load and clean plain
text. Format-specific extraction is a separate, offline concern (see the
converter scripts), not something load_documents() does itself - see
docs/decisions.md for why (Concept 34's onward reasoning about keeping the
live pipeline simple, applied here to ingestion).
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """
    Normalize whitespace so downstream chunking operates on predictable
    text: consistent line endings, no repeated spaces/blank lines, no
    leading/trailing whitespace. Public (not _clean) since Track H's
    converter scripts reuse this exact normalization, rather than each
    reimplementing their own - one definition of "clean," not three.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def load_documents(corpus_dir: str | Path = "data/processed") -> list[dict]:
    """Load and clean every .txt file in corpus_dir. Returns [{"id", "text", "source_path"}, ...]."""
    corpus_dir = Path(corpus_dir)
    paths = sorted(corpus_dir.glob("*.txt"))
    logger.info("Loading documents from %s (%d .txt file(s) found)", corpus_dir, len(paths))

    docs = []
    for path in paths:
        raw_text = path.read_text(encoding="utf-8")
        cleaned = clean_text(raw_text)
        doc_id = path.stem
        docs.append({"id": doc_id, "text": cleaned, "source_path": str(path)})
        logger.info(
            "  %s: %d chars raw -> %d chars cleaned", doc_id, len(raw_text), len(cleaned)
        )

    logger.info("Loaded %d document(s)", len(docs))
    return docs


if __name__ == "__main__":
    from src.utils.logging_config import configure_logging

    configure_logging()
    for d in load_documents():
        preview = d["text"][:60].replace("\n", " ")
        print(f"[{d['id']}] ({len(d['text'])} chars) {preview}...")
