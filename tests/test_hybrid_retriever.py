"""
Concept 19 — hybrid search (BM25 + vector, fused via RRF).

Two kinds of tests:
  - BM25-only unit tests (test_bm25_rank_*): the module's own logic, using a
    small hand-crafted fake collection - no Chroma, no embedding model, so
    these run instantly. Demonstrate BM25 rewarding exact term overlap,
    which is the whole reason hybrid search exists.
  - hybrid_retrieve() regression tests, against the real fixture corpus via
    the shared populated_test_collection fixture (tests/conftest.py):
    confirms fusing in BM25 doesn't regress the known-good results the
    pure-vector retriever already gets right (test_retrieval.py).
"""

from __future__ import annotations

import pytest
from src.retrieval.bm25_index import bm25_rank, build_bm25_index
from src.retrieval.retriever import hybrid_retrieve
from tests.test_retrieval import KNOWN_QUERIES


class _FakeCollection:
    """Minimal stand-in for a Chroma collection - only .get(include=...)
    is needed by bm25_index.py."""

    def __init__(self, ids: list[str], documents: list[str]):
        self._ids = ids
        self._documents = documents

    def get(self, include=None):
        return {"ids": self._ids, "documents": self._documents}


# --- bm25_index.py unit tests ---


def test_build_bm25_index_matches_chunk_ids_to_corpus_size():
    ids = ["chunk-a", "chunk-b"]
    documents = ["hello world", "goodbye world"]
    collection = _FakeCollection(ids, documents)

    bm25, chunk_ids = build_bm25_index(collection)

    assert chunk_ids == ids
    assert bm25.corpus_size == len(documents)


def test_bm25_rank_favors_exact_term_match():
    ids = ["chunk-a", "chunk-b", "chunk-c"]
    documents = [
        "Stars undergo nuclear fusion, converting hydrogen into helium.",
        "The exoplanet Proxima Centauri b orbits within its star's habitable zone.",
        "Many astronomical objects emit various forms of electromagnetic radiation.",
    ]
    collection = _FakeCollection(ids, documents)

    ranked = bm25_rank(collection, "Proxima Centauri b", top_n=3)

    # chunk-b is the only chunk containing the exact query terms - BM25
    # should surface it first, ahead of chunks that are merely on-topic.
    assert ranked[0] == "chunk-b"


def test_bm25_rank_respects_top_n():
    ids = ["chunk-a", "chunk-b", "chunk-c"]
    documents = ["mars is red", "mars has two moons", "venus is hot"]
    collection = _FakeCollection(ids, documents)

    ranked = bm25_rank(collection, "mars", top_n=1)

    assert len(ranked) == 1


# --- hybrid_retrieve() regression tests against the real fixture corpus ---


@pytest.mark.integration
@pytest.mark.parametrize("question,expected_doc_id", KNOWN_QUERIES)
def test_hybrid_retrieve_returns_expected_doc_as_top_hit(
    populated_test_collection, question, expected_doc_id
):
    hits = hybrid_retrieve(question, top_k=3)

    assert len(hits) > 0
    assert hits[0]["doc_id"] == expected_doc_id


@pytest.mark.integration
def test_hybrid_retrieve_hits_are_sorted_by_descending_rrf_score(populated_test_collection):
    hits = hybrid_retrieve("How far is Proxima Centauri from Earth?", top_k=3)

    scores = [hit["rrf_score"] for hit in hits]
    assert scores == sorted(scores, reverse=True)
