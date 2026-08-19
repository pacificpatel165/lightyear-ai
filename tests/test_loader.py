"""
Track H, Concept 57 — unit tests for src/ingestion/loader.py's folder-based
doc id logic (doc_id_from_path()) and load_documents()'s recursive lookup.

The integration test (test_ingestion_pipeline_integration.py) exercises
load_documents() against the real fixture corpus, but that corpus doesn't
currently have nested folders - these tests cover the id-derivation rule
directly against small, throwaway tmp_path trees instead.
"""

from __future__ import annotations

from pathlib import Path

from src.ingestion.loader import doc_id_from_path, load_documents


def test_doc_id_from_path_loose_file_uses_stem(tmp_path):
    corpus_dir = tmp_path
    path = corpus_dir / "black-holes.txt"

    assert doc_id_from_path(path, corpus_dir) == "black-holes"


def test_doc_id_from_path_one_folder_deep_joins_folder_and_stem(tmp_path):
    corpus_dir = tmp_path
    path = corpus_dir / "saturn" / "exploration.txt"

    assert doc_id_from_path(path, corpus_dir) == "saturn-exploration"


def test_doc_id_from_path_drops_only_the_outermost_umbrella_folder(tmp_path):
    corpus_dir = tmp_path
    path = corpus_dir / "planets" / "saturn" / "moons" / "xyz-moon.txt"

    # "planets" is the umbrella and gets dropped; "saturn" and "moons" don't.
    assert doc_id_from_path(path, corpus_dir) == "saturn-moons-xyz-moon"


def test_doc_id_from_path_matches_existing_flat_corpus_ids(tmp_path):
    # Backward-compatibility check: nesting an existing source one folder
    # deep under its old umbrella-less id should reproduce that same id,
    # so no existing eval question or benchmark entry needs to change.
    corpus_dir = tmp_path
    path = corpus_dir / "universe" / "galaxies" / "milky-way-esa.txt"

    assert doc_id_from_path(path, corpus_dir) == "galaxies-milky-way-esa"


def test_load_documents_recurses_into_topic_subfolders(tmp_path):
    (tmp_path / "saturn").mkdir()
    (tmp_path / "top-level.txt").write_text("Loose top-level doc.")
    (tmp_path / "saturn" / "facts.txt").write_text("Saturn facts.")
    (tmp_path / "saturn" / "moons.txt").write_text("Saturn moons.")

    docs = load_documents(tmp_path)

    ids = sorted(d["id"] for d in docs)
    assert ids == ["saturn-facts", "saturn-moons", "top-level"]
