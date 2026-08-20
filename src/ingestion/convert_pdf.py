"""
Track H — offline PDF -> clean .txt converter.

Not part of the live app pipeline (load_documents()/build_index.py never
import this) - a one-time, manually-run step for adding new PDF sources to
the corpus. Reads data/raw/**/*.pdf (original, unmodified downloads - kept
out of git, see .gitignore and docs/decisions.md), extracts text with
pypdf, runs it through the same whitespace normalization
load_documents() applies to every other source (src/ingestion/loader.py's
clean_text() - reused, not reimplemented, so there's one definition of
"clean" for the whole corpus), and writes one clean .txt per input PDF -
ready for load_documents() to pick up on the next ingestion run,
indistinguishable from a hand-written source.

Concept 57: raw_dir can nest sources in topic/subtopic folders (e.g.
data/raw/saturn/facts.pdf) - this script recurses to find them and mirrors
the same relative folder structure under output_dir (data/processed/saturn/
facts.txt). It does no id computation itself; that happens once, at load
time, in loader.py's doc_id_from_path() - see that function for the actual
folder->id rule. This script's only job is get the text out and put it in
the same place, relatively speaking, that it came from.

Run with:
    uv sync --extra ingest
    uv run python -m src.ingestion.convert_pdf
"""

from __future__ import annotations

import logging
from pathlib import Path

from pypdf import PdfReader

from src.ingestion.loader import clean_text
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)


def convert_pdf(pdf_path: Path, raw_dir: Path, output_dir: Path) -> Path:
    """
    Extracts and cleans one PDF's text, writes it to output_dir at the same
    relative path (folders included) it had under raw_dir, returns the
    output path.
    """
    reader = PdfReader(str(pdf_path))
    raw_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    cleaned = clean_text(raw_text)

    relative_dir = pdf_path.relative_to(raw_dir).parent
    output_path = output_dir / relative_dir / f"{pdf_path.stem}.txt"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(cleaned, encoding="utf-8")

    logger.info(
        "%s: %d page(s), %d chars raw -> %d chars cleaned -> %s",
        pdf_path.name,
        len(reader.pages),
        len(raw_text),
        len(cleaned),
        output_path,
    )
    return output_path


def convert_all(
    raw_dir: str | Path = "data/raw", output_dir: str | Path = "data/processed"
) -> list[Path]:
    """Converts every *.pdf anywhere under raw_dir into a clean .txt at
    the matching path under output_dir."""
    raw_dir, output_dir = Path(raw_dir), Path(output_dir)
    pdf_paths = sorted(raw_dir.rglob("*.pdf"))
    logger.info("Found %d PDF(s) under %s", len(pdf_paths), raw_dir)
    return [convert_pdf(path, raw_dir, output_dir) for path in pdf_paths]


def main() -> None:
    configure_logging()
    outputs = convert_all()
    print(f"Converted {len(outputs)} PDF(s) into data/processed/.")


if __name__ == "__main__":
    main()
