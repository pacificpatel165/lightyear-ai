"""
Concept 32 — unit tests for recommendation logic.

build_recommendations() is pure (plain data in, plain data out) - no I/O,
no mocking, exhaustive fixture-based tests, same style as test_sm2.py.
get_recommendations() (the I/O wrapper) gets one lighter test with
flashcard_store/loader mocked, since the wrapper's own logic is just
"fetch, then delegate."
"""

from __future__ import annotations

from unittest.mock import Mock

from src.features import recommendations
from src.features.recommendations import build_recommendations, get_recommendations

TODAY = "2026-08-04"


def test_overdue_flashcard_is_recommended_first():
    flashcards = [
        {
            "id": 1,
            "front": "Q1",
            "source_chunk_id": "mars-basics-0",
            "ease_factor": 2.5,
            "next_review_date": "2026-08-01",
        },
    ]
    result = build_recommendations(flashcards, all_doc_ids=["mars-basics"], today=TODAY)

    assert result[0]["type"] == "overdue_review"
    assert result[0]["flashcard_id"] == 1
    assert "3 day(s) overdue" in result[0]["reason"]


def test_overdue_flashcards_sorted_most_overdue_first():
    flashcards = [
        {
            "id": 1,
            "front": "less overdue",
            "source_chunk_id": "mars-basics-0",
            "ease_factor": 2.5,
            "next_review_date": "2026-08-03",
        },
        {
            "id": 2,
            "front": "more overdue",
            "source_chunk_id": "mars-basics-0",
            "ease_factor": 2.5,
            "next_review_date": "2026-08-01",
        },
    ]
    result = build_recommendations(flashcards, all_doc_ids=["mars-basics"], today=TODAY)

    overdue_fronts = [r["front"] for r in result if r["type"] == "overdue_review"]
    assert overdue_fronts == ["more overdue", "less overdue"]


def test_weak_flashcard_recommended_when_not_overdue():
    flashcards = [
        {
            "id": 1,
            "front": "Q1",
            "source_chunk_id": "the-sun-0",
            "ease_factor": 1.8,
            "next_review_date": "2026-08-10",
        },
    ]
    result = build_recommendations(flashcards, all_doc_ids=["the-sun"], today=TODAY)

    assert len(result) == 1
    assert result[0]["type"] == "weak_topic"
    assert result[0]["flashcard_id"] == 1


def test_weak_flashcards_sorted_lowest_ease_first():
    flashcards = [
        {
            "id": 1,
            "front": "less weak",
            "source_chunk_id": "a-0",
            "ease_factor": 1.9,
            "next_review_date": "2026-08-10",
        },
        {
            "id": 2,
            "front": "more weak",
            "source_chunk_id": "a-0",
            "ease_factor": 1.4,
            "next_review_date": "2026-08-10",
        },
    ]
    result = build_recommendations(flashcards, all_doc_ids=["a"], today=TODAY)

    weak_fronts = [r["front"] for r in result if r["type"] == "weak_topic"]
    assert weak_fronts == ["more weak", "less weak"]


def test_card_that_is_both_overdue_and_weak_is_only_listed_once_as_overdue():
    flashcards = [
        {
            "id": 1,
            "front": "Q1",
            "source_chunk_id": "mars-basics-0",
            "ease_factor": 1.5,
            "next_review_date": "2026-08-01",
        },
    ]
    result = build_recommendations(flashcards, all_doc_ids=["mars-basics"], today=TODAY)

    assert len(result) == 1
    assert result[0]["type"] == "overdue_review"


def test_uncovered_topics_recommended_for_docs_with_no_flashcards():
    flashcards = [
        {
            "id": 1,
            "front": "Q1",
            "source_chunk_id": "mars-basics-0",
            "ease_factor": 2.5,
            "next_review_date": "2026-08-10",
        },
    ]
    all_doc_ids = ["mars-basics", "the-sun", "light-year"]

    result = build_recommendations(flashcards, all_doc_ids, today=TODAY)

    uncovered = [r["doc_id"] for r in result if r["type"] == "uncovered_topic"]
    assert set(uncovered) == {"the-sun", "light-year"}
    assert "mars-basics" not in uncovered


def test_no_recommendations_when_everything_is_fine():
    flashcards = [
        {
            "id": 1,
            "front": "Q1",
            "source_chunk_id": "mars-basics-0",
            "ease_factor": 2.6,
            "next_review_date": "2026-08-10",
        },
    ]
    result = build_recommendations(flashcards, all_doc_ids=["mars-basics"], today=TODAY)

    assert result == []


def test_recommendation_order_is_overdue_then_weak_then_uncovered():
    flashcards = [
        {
            "id": 1,
            "front": "weak card",
            "source_chunk_id": "the-sun-0",
            "ease_factor": 1.7,
            "next_review_date": "2026-08-10",
        },
        {
            "id": 2,
            "front": "overdue card",
            "source_chunk_id": "mars-basics-0",
            "ease_factor": 2.5,
            "next_review_date": "2026-08-01",
        },
    ]
    all_doc_ids = ["mars-basics", "the-sun", "light-year"]

    result = build_recommendations(flashcards, all_doc_ids, today=TODAY)

    types_in_order = [r["type"] for r in result]
    assert types_in_order == ["overdue_review", "weak_topic", "uncovered_topic"]


# --- get_recommendations() wrapper ---


def test_get_recommendations_fetches_and_delegates(monkeypatch):
    fake_flashcards = [
        {
            "id": 1,
            "front": "Q1",
            "source_chunk_id": "mars-basics-0",
            "ease_factor": 2.5,
            "next_review_date": "2026-08-10",
        }
    ]
    fake_docs = [{"id": "mars-basics", "text": "..."}, {"id": "the-sun", "text": "..."}]

    monkeypatch.setattr(
        recommendations.flashcard_store, "get_all_flashcards", Mock(return_value=fake_flashcards)
    )
    monkeypatch.setattr(recommendations, "load_documents", Mock(return_value=fake_docs))

    result = get_recommendations()

    uncovered = [r["doc_id"] for r in result if r["type"] == "uncovered_topic"]
    assert uncovered == ["the-sun"]
