"""
Real document loader (Track B, Concept 10).

Replaces the spike's hardcoded SAMPLE_DOCS (sample_data.py) with file-based
loading from data/raw/ — content now lives in data files, not Python
source, so adding a document means dropping in a .txt file, not editing
code. Plain .txt is the deliberate scope here: PDF/HTML parsing is a
separate format-handling concern, not part of "loading and cleaning."
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)


def _clean(text: str) -> str:
    """
    Normalize whitespace so downstream chunking operates on predictable
    text: consistent line endings, no repeated spaces/blank lines, no
    leading/trailing whitespace.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def load_documents(raw_dir: str | Path = "data/raw") -> list[dict]:
    """Load and clean every .txt file in raw_dir. Returns [{"id", "text", "source_path"}, ...]."""
    raw_dir = Path(raw_dir)
    paths = sorted(raw_dir.glob("*.txt"))
    logger.info("Loading documents from %s (%d .txt file(s) found)", raw_dir, len(paths))

    docs = []
    for path in paths:
        raw_text = path.read_text(encoding="utf-8")
        cleaned = _clean(raw_text)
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
