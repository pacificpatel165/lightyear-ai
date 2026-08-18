"""
Concept 15 — integration test for the real ingestion pipeline.

Unlike test_chunker.py (pure functions, isolated), this exercises the actual
chain: load_documents() -> chunk_documents() -> embed_texts() -> Chroma
add/count, using the real data/processed fixture corpus (moved here from
data/raw/ in Track H - see src/ingestion/loader.py's module docstring).

Two things this test deliberately does NOT mock, unlike the LLM-calling
tests in Track D:
  - The embedding model (sentence-transformers) - it's local and free, no
    API quota to protect, so calling it for real is the whole point of an
    integration test (per CLAUDE.md: mock LLM calls, not local CPU work).
  - The document fixtures in data/processed/ - this IS the fixture corpus
    the learning plan means by "ingest the fixture corpus."

What it DOES isolate: the vector store. src/retrieval/vector_store.py
hardcodes its DB path and collection name (fine for the spike/app), so this
test monkeypatches both to a pytest tmp_path + a test-only collection name,
rather than writing into the real data/chroma_db/ the app actually uses.
"""

from __future__ import annotations

import pytest

from src.ingestion.chunker import chunk_documents
from src.ingestion.loader import load_documents
from src.retrieval import vector_store
from src.retrieval.embedder import embed_texts

pytestmark = pytest.mark.integration  # every test here uses the real embedding model + Chroma

_EXPECTED_EMBEDDING_DIM = 384  # all-MiniLM-L6-v2's fixed output size


def test_load_and_chunk_fixture_corpus_produces_records():
    docs = load_documents("data/processed")
    assert len(docs) > 0, "expected the real data/processed/*.txt fixtures to be present"

    records = chunk_documents(docs)

    assert len(records) >= len(docs)  # at least one chunk per doc
    for record in records:
        assert record["doc_id"]
        assert record["chunk_id"].startswith(record["doc_id"])
        assert record["text"]  # never an empty chunk


def test_embed_chunks_returns_one_vector_of_expected_dimension_per_chunk():
    docs = load_documents("data/processed")
    records = chunk_documents(docs)

    embeddings = embed_texts([r["text"] for r in records])

    assert len(embeddings) == len(records)
    for vector in embeddings:
        assert len(vector) == _EXPECTED_EMBEDDING_DIM


def test_full_pipeline_round_trips_through_an_isolated_vector_store(tmp_path, monkeypatch):
    # Redirect vector_store's persistence to a throwaway location so this
    # test never touches the app's real data/chroma_db/ or "lightyear_spike"
    # collection.
    monkeypatch.setattr(vector_store, "_DB_PATH", str(tmp_path / "test_chroma_db"))
    monkeypatch.setattr(vector_store, "_COLLECTION_NAME", "test_integration_collection")

    docs = load_documents("data/processed")
    records = chunk_documents(docs)
    embeddings = embed_texts([r["text"] for r in records])

    collection = vector_store.get_collection()
    assert collection.count() == 0  # fresh, isolated collection

    vector_store.add_chunks(collection, records, embeddings)
    assert collection.count() == len(records)

    # Sanity check: querying with a chunk's own embedding should return
    # that same chunk as the top (closest) result.
    probe = records[0]
    result = collection.query(query_embeddings=[embeddings[0]], n_results=1)
    assert result["ids"][0][0] == probe["chunk_id"]

    vector_store.reset_collection()
