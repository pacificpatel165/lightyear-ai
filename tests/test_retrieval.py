"""
Concept 18 — test that a known query retrieves the expected chunk.

Concept 15's integration test only checked that a chunk's own embedding
retrieves itself (a self-consistency sanity check). This test formalizes
docs/eval-questions.md for the retrieval layer alone (no LLM call, no
generation cost): does retriever.retrieve() actually surface the correct
source document for a real astronomy question, using the real embedding
model and the real fixture corpus.

Isolated from the real data/chroma_db/ via the shared `populated_test_collection`
fixture in tests/conftest.py (ingests the fixture corpus once per module,
into a throwaway Chroma collection).
"""

from __future__ import annotations

import pytest

from src.retrieval import retriever

pytestmark = pytest.mark.integration  # every test here uses the real embedding model + Chroma

# Mirrors docs/eval-questions.md - known question -> expected source document.
KNOWN_QUERIES = [
    ("How far is Proxima Centauri from Earth?", "proxima-centauri"),
    ("What is a light-year actually measuring?", "light-year"),
    ("What type of star is the Sun?", "the-sun"),
    ("What causes the Moon's phases?", "moon-phases"),
    ("How long is a day on Mars compared to Earth?", "mars-basics"),
]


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
