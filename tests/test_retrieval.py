"""
Concept 18 — test that a known query retrieves the expected chunk.

Concept 15's integration test only checked that a chunk's own embedding
retrieves itself (a self-consistency sanity check). This test formalizes
docs/eval-questions.md for the retrieval layer alone (no LLM call, no
generation cost): does retriever.retrieve() actually surface the correct
source document for a real astronomy question, using the real embedding
model and the real fixture corpus.

Isolated from the real chroma_db/ the same way as the ingestion integration
test - but scoped to the whole module (ingest once, reuse across every
question) rather than per-test, since re-embedding all 5 fixture docs for
each of 5 questions would be needlessly slow. pytest's `monkeypatch` fixture
is function-scoped only, so at module scope this does the same
save-original / set-temp / restore-in-finally by hand that monkeypatch does
for you automatically at function scope.
"""

from __future__ import annotations

import pytest

from src.ingestion.chunker import chunk_documents
from src.ingestion.loader import load_documents
from src.retrieval import retriever, vector_store
from src.retrieval.embedder import embed_texts

# Mirrors docs/eval-questions.md - known question -> expected source document.
KNOWN_QUERIES = [
    ("How far is Proxima Centauri from Earth?", "proxima-centauri"),
    ("What is a light-year actually measuring?", "light-year"),
    ("What type of star is the Sun?", "the-sun"),
    ("What causes the Moon's phases?", "moon-phases"),
    ("How long is a day on Mars compared to Earth?", "mars-basics"),
]


@pytest.fixture(scope="module")
def populated_test_collection(tmp_path_factory):
    """Ingests the real fixture corpus into an isolated, throwaway collection."""
    original_db_path = vector_store._DB_PATH
    original_collection_name = vector_store._COLLECTION_NAME

    tmp_dir = tmp_path_factory.mktemp("retrieval_test_db")
    vector_store._DB_PATH = str(tmp_dir)
    vector_store._COLLECTION_NAME = "test_retrieval_collection"

    try:
        docs = load_documents("data/raw")
        records = chunk_documents(docs)
        embeddings = embed_texts([r["text"] for r in records])
        collection = vector_store.get_collection()
        vector_store.add_chunks(collection, records, embeddings)
        yield collection
    finally:
        vector_store._DB_PATH = original_db_path
        vector_store._COLLECTION_NAME = original_collection_name


@pytest.mark.parametrize("question,expected_doc_id", KNOWN_QUERIES)
def test_retrieve_returns_expected_doc_as_top_hit(
    populated_test_collection, question, expected_doc_id
):
    hits = retriever.retrieve(question, top_k=3)

    assert len(hits) > 0
    assert hits[0]["doc_id"] == expected_doc_id


def test_retrieve_hits_are_sorted_by_ascending_distance(populated_test_collection):
    hits = retriever.retrieve("How far is Proxima Centauri from Earth?", top_k=3)

    distances = [hit["distance"] for hit in hits]
    assert distances == sorted(distances)
