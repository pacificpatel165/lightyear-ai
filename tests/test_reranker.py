"""
Concept 20 — cross-encoder reranking.

Two kinds of tests, same split as test_hybrid_retriever.py:
  - rerank() mechanics (test_rerank_*): a fake cross-encoder with
    hand-picked scores, isolating "does rerank() sort/truncate/tag
    correctly" from "does the real model produce sensible relevance
    judgments" - the latter is inherently a live-model concern, covered by
    the regression sweep below instead.
  - retrieve_reranked() regression tests against the real fixture corpus,
    via the shared populated_test_collection fixture: confirms adding a
    reranking stage on top of hybrid_retrieve() doesn't regress the
    known-good results.
"""

from __future__ import annotations

import pytest

from src.retrieval import reranker
from src.retrieval.retriever import retrieve_reranked
from tests.test_retrieval import KNOWN_QUERIES


class _FakeCrossEncoder:
    """Minimal stand-in for sentence_transformers.CrossEncoder - only .predict() is needed."""

    def __init__(self, scores: list[float]):
        self._scores = scores

    def predict(self, pairs):
        assert len(pairs) == len(self._scores)
        return self._scores


# --- rerank() mechanics ---


def test_rerank_sorts_by_score_descending_and_truncates_to_top_k(monkeypatch):
    candidates = [
        {"chunk_id": "a", "doc_id": "doc-a", "text": "text a"},
        {"chunk_id": "b", "doc_id": "doc-b", "text": "text b"},
        {"chunk_id": "c", "doc_id": "doc-c", "text": "text c"},
    ]
    monkeypatch.setattr(reranker, "get_reranker", lambda: _FakeCrossEncoder([0.1, 0.9, 0.5]))

    results = reranker.rerank("some query", candidates, top_k=2)

    assert [r["chunk_id"] for r in results] == ["b", "c"]  # highest scores first, low one dropped
    assert results[0]["rerank_score"] == pytest.approx(0.9)
    assert results[1]["rerank_score"] == pytest.approx(0.5)


def test_rerank_preserves_original_candidate_fields(monkeypatch):
    candidates = [{"chunk_id": "a", "doc_id": "doc-a", "text": "text a", "rrf_score": 0.03}]
    monkeypatch.setattr(reranker, "get_reranker", lambda: _FakeCrossEncoder([0.7]))

    results = reranker.rerank("query", candidates, top_k=1)

    assert results[0]["rrf_score"] == 0.03  # untouched, rerank_score just added on top
    assert results[0]["rerank_score"] == pytest.approx(0.7)


def test_rerank_empty_candidates_returns_empty_list():
    assert reranker.rerank("query", [], top_k=3) == []


# --- retrieve_reranked() regression tests against the real fixture corpus ---


@pytest.mark.integration
@pytest.mark.parametrize("question,expected_doc_id", KNOWN_QUERIES)
def test_retrieve_reranked_returns_expected_doc_as_top_hit(
    populated_test_collection, question, expected_doc_id
):
    hits = retrieve_reranked(question, top_k=3)

    assert len(hits) > 0
    assert hits[0]["doc_id"] == expected_doc_id
