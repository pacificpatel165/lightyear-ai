"""
Real document loader (Track B, Concept 10; corpus layout revised Track H;
folder-based topic/subtopic organization added Track H, Concept 57).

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

data/processed/ can nest files in topic/subtopic folders (e.g.
saturn/moons.txt), mirroring whatever structure data/raw/ used - this
function recurses to find them all, and doc_id_from_path() derives each
document's id from its folder position rather than requiring every source
to be manually prefixed by hand. See that function's docstring for the
exact rule.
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


def doc_id_from_path(path: Path, corpus_dir: Path) -> str:
    """
    Derives a doc id from a file's position in the corpus tree (Track H,
    Concept 57 folder reorganization). The rule is purely positional, not a
    judgment call about which folder names are "real" topics: when a file
    sits *two or more* folders deep under corpus_dir, the outermost of those
    folders is treated as an organizational umbrella (e.g. "planets",
    "universe") and dropped; every folder below that, plus the filename
    stem, is kept and joined with hyphens. A file with only one folder level
    keeps it - that folder isn't an umbrella, it *is* the topic - and a file
    sitting directly in corpus_dir with no subfolder has nothing to drop
    either way, so its id is just its stem. Both cases are unchanged from
    before this reorganization, which is what keeps every pre-existing id
    (saturn-facts, black-holes, ...) identical rather than needing a rename.

    Examples (relative to corpus_dir):
      "black-holes.txt"                    -> "black-holes"       (0 folders)
      "saturn/exploration.txt"             -> "saturn-exploration" (1 folder, kept)
      "planets/saturn/exploration.txt"     -> "saturn-exploration" (2 folders, outer dropped)
      "planets/saturn/moons/xyz-moon.txt"  -> "saturn-moons-xyz-moon"

    Known limitation: this can only guarantee unique ids if folder names
    below the umbrella don't repeat across two different umbrellas (e.g.
    "planets/saturn/facts.txt" and "moons-catalog/saturn/facts.txt" would
    both produce "saturn-facts"). Not a realistic risk at this corpus's
    size, but a real one worth knowing rather than silently trusting.
    """
    rel = path.relative_to(corpus_dir)
    folders = list(rel.parts[:-1])
    if len(folders) >= 2:
        folders = folders[1:]  # drop the outermost umbrella folder
    return "-".join([*folders, rel.stem])


def load_documents(corpus_dir: str | Path = "data/processed") -> list[dict]:
    """
    Load and clean every .txt file anywhere under corpus_dir, including
    nested topic/subtopic folders (Track H, Concept 57). Returns
    [{"id", "text", "source_path"}, ...], with "id" derived from the file's
    path via doc_id_from_path() - see that function for the folder->id rule.
    """
    corpus_dir = Path(corpus_dir)
    paths = sorted(corpus_dir.rglob("*.txt"))
    logger.info("Loading documents from %s (%d .txt file(s) found)", corpus_dir, len(paths))

    docs = []
    for path in paths:
        raw_text = path.read_text(encoding="utf-8")
        cleaned = clean_text(raw_text)
        doc_id = doc_id_from_path(path, corpus_dir)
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
