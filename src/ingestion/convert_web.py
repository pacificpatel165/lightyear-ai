"""
Track H — offline saved-HTML -> clean .txt converter.

Same offline, not-part-of-the-live-pipeline treatment as convert_pdf.py.
Reads data/raw/**/*.html (already downloaded/saved locally - fetching a
page is a separate, manual step; this script never makes a network call
itself), extracts the real article content with trafilatura rather than
hand-rolled BeautifulSoup selectors - boilerplate removal (stripping nav/
ads/footers reliably across different sites) is exactly the kind of
already-well-solved problem this project already defers to a library for
elsewhere (sentence-transformers, chromadb), not something worth
reinventing per source. Runs the result through the same whitespace
normalization every other source gets (src/ingestion/loader.py's
clean_text()) and writes one clean .txt per input page.

Concept 57: raw_dir can nest sources in topic/subtopic folders (e.g.
data/raw/saturn/facts.html) - this script recurses to find them and
mirrors the same relative folder structure under output_dir. See
convert_pdf.py's module docstring for the full reasoning (same design,
shared here rather than repeated).

Run with:
    uv sync --extra ingest
    uv run python -m src.ingestion.convert_web
"""

from __future__ import annotations

import logging
from pathlib import Path

import trafilatura

from src.ingestion.loader import clean_text
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

# Saved pages aren't always UTF-8, even when Chrome names the file .html -
# a page the original server sent as Windows-1252 (common on older .gov/.edu
# sites - smart quotes, en/em dashes, degree signs) round-trips through
# "Save As" with those original bytes intact. Try UTF-8 first since it's the
# common case, then the encodings most likely to explain a raw .html file
# failing to decode as UTF-8. latin-1 always succeeds (it maps every byte
# 0-255), so it's a last resort, not a real fallback - if we get there,
# whether the text is genuinely useful is a real question.
_ENCODING_FALLBACKS = ("utf-8", "cp1252", "latin-1")


def _read_html_text(html_path: Path) -> tuple[str, str] | tuple[None, None]:
    """Returns (text, encoding_used), or (None, None) if every fallback failed."""
    for encoding in _ENCODING_FALLBACKS:
        try:
            return html_path.read_text(encoding=encoding), encoding
        except UnicodeDecodeError:
            continue
    return None, None


def convert_html(html_path: Path, raw_dir: Path, output_dir: Path) -> Path | None:
    """
    Extracts and cleans one saved HTML page's main content, writes it to
    output_dir at the same relative path (folders included) it had under
    raw_dir, returns the output path - or None if the file couldn't be
    decoded as text at all, or if trafilatura found no extractable content
    (e.g. a JS-rendered page with nothing in the raw HTML). Either way
    nothing is written and the caller should look at the source instead of
    trusting a silently empty file. One bad file is logged and skipped -
    it never takes down the rest of the batch.
    """
    raw_html, encoding = _read_html_text(html_path)
    if raw_html is None:
        logger.warning(
            "%s: could not decode as text (tried %s) - skipping.",
            html_path.name,
            ", ".join(_ENCODING_FALLBACKS),
        )
        return None
    if encoding != "utf-8":
        logger.warning(
            "%s: not valid UTF-8, decoded as %s instead - check the output for mangled characters.",
            html_path.name,
            encoding,
        )
    extracted = trafilatura.extract(raw_html)
    if not extracted:
        logger.warning("%s: trafilatura extracted no content - skipping.", html_path.name)
        return None

    cleaned = clean_text(extracted)
    relative_dir = html_path.relative_to(raw_dir).parent
    output_path = output_dir / relative_dir / f"{html_path.stem}.txt"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(cleaned, encoding="utf-8")

    logger.info(
        "%s: %d chars extracted -> %d chars cleaned -> %s",
        html_path.name,
        len(extracted),
        len(cleaned),
        output_path,
    )
    return output_path


def convert_all(
    raw_dir: str | Path = "data/raw", output_dir: str | Path = "data/processed"
) -> list[Path]:
    """Converts every *.html anywhere under raw_dir into a clean .txt at
    the matching path under output_dir (skipping any that yield nothing)."""
    raw_dir, output_dir = Path(raw_dir), Path(output_dir)
    html_paths = sorted(raw_dir.rglob("*.html"))
    logger.info("Found %d HTML file(s) under %s", len(html_paths), raw_dir)
    outputs = [convert_html(path, raw_dir, output_dir) for path in html_paths]
    return [path for path in outputs if path is not None]


def main() -> None:
    configure_logging()
    outputs = convert_all()
    print(f"Converted {len(outputs)} web page(s) into data/processed/.")


if __name__ == "__main__":
    main()
