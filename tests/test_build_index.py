"""
Concept 41 — integration test for build_index() (src/ingestion/build_index.py).

build_index() is a thin wrapper around the same load -> chunk -> embed ->
store chain test_ingestion_pipeline_integration.py already exercises
directly - this test just confirms the wrapper itself round-trips
correctly end to end, using the same isolated-vector-store pattern (real
embedding model, real Chroma, redirected to a throwaway path/collection so
the app's real data/chroma_db/ is never touched).
"""

from __future__ import annotations

import pytest
from src.ingestion.build_index import build_index
from src.retrieval import vector_store

pytestmark = pytest.mark.integration  # real embedding model + Chroma


def test_build_index_populates_an_isolated_collection_from_the_fixture_corpus(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(vector_store, "_DB_PATH", str(tmp_path / "test_chroma_db"))
    monkeypatch.setattr(vector_store, "_COLLECTION_NAME", "test_build_index_collection")

    build_index("data/processed")

    collection = vector_store.get_collection()
    assert collection.count() > 0


def test_build_index_resets_any_existing_collection_first(tmp_path, monkeypatch):
    monkeypatch.setattr(vector_store, "_DB_PATH", str(tmp_path / "test_chroma_db"))
    monkeypatch.setattr(vector_store, "_COLLECTION_NAME", "test_build_index_collection")

    build_index("data/processed")
    first_count = vector_store.get_collection().count()

    build_index("data/processed")  # rerunning shouldn't double the chunk count
    second_count = vector_store.get_collection().count()

    assert first_count == second_count
