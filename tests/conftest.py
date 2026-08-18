"""Shared pytest fixtures for LightYear AI tests.

Add fixtures here as the pipeline grows — e.g. a small fixed set of sample
documents for ingestion tests, or a fake/mock LLM client so retrieval and
generation logic can be tested without burning API quota.
"""

import sys
from pathlib import Path

import pytest

# Make `src` importable as a package during tests without installing the project.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.ingestion.chunker import chunk_documents  # noqa: E402
from src.ingestion.loader import load_documents  # noqa: E402
from src.retrieval import vector_store  # noqa: E402
from src.retrieval.embedder import embed_texts  # noqa: E402


@pytest.fixture(scope="module")
def populated_test_collection(tmp_path_factory):
    """
    Ingests the real data/processed fixture corpus into an isolated, throwaway
    Chroma collection - shared across every test module that needs a
    populated index (test_retrieval.py, test_hybrid_retriever.py), so the
    real embedding model only runs once per test module, not once per test.

    Module-scoped, so plain manual save/restore is used instead of the
    (function-scoped-only) `monkeypatch` fixture - this is essentially what
    monkeypatch does under the hood, just without its automatic-revert-on-
    failure guarantee, hence the explicit try/finally.
    """
    original_db_path = vector_store._DB_PATH
    original_collection_name = vector_store._COLLECTION_NAME

    tmp_dir = tmp_path_factory.mktemp("retrieval_test_db")
    vector_store._DB_PATH = str(tmp_dir)
    vector_store._COLLECTION_NAME = "test_retrieval_collection"

    try:
        docs = load_documents("data/processed")
        records = chunk_documents(docs)
        embeddings = embed_texts([r["text"] for r in records])
        collection = vector_store.get_collection()
        vector_store.add_chunks(collection, records, embeddings)
        yield collection
    finally:
        vector_store._DB_PATH = original_db_path
        vector_store._COLLECTION_NAME = original_collection_name
