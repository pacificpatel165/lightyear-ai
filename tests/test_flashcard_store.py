"""
Concept 30 — tests for flashcard_store.py's SQLite persistence.

Isolated from the real data/flashcards.db via monkeypatch, redirecting
_DB_PATH to a pytest tmp_path - same isolation pattern used for Chroma back
in test_ingestion_pipeline_integration.py (Concept 15).
"""

from __future__ import annotations

import datetime

import pytest

from src.features import flashcard_store

pytestmark = pytest.mark.integration  # real SQLite I/O (isolated, still fast)


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(flashcard_store, "_DB_PATH", str(tmp_path / "test_flashcards.db"))


def test_add_flashcard_sets_default_sm2_state():
    card_id = flashcard_store.add_flashcard("front text", "back text", "chunk-0")

    due = flashcard_store.get_due_flashcards()
    assert len(due) == 1
    card = due[0]
    assert card["id"] == card_id
    assert card["front"] == "front text"
    assert card["back"] == "back text"
    assert card["source_chunk_id"] == "chunk-0"
    assert card["ease_factor"] == 2.5
    assert card["interval"] == 0
    assert card["repetitions"] == 0


def test_get_due_flashcards_excludes_cards_due_in_the_future():
    flashcard_store.add_flashcard("due today", "back", "chunk-0")
    card_id_future = flashcard_store.add_flashcard("due later", "back", "chunk-1")

    # A real review pushes this card's next_review_date to tomorrow.
    flashcard_store.review_flashcard(card_id_future, grade=5)

    due = flashcard_store.get_due_flashcards()
    fronts = [c["front"] for c in due]
    assert "due today" in fronts
    assert "due later" not in fronts


def test_review_flashcard_updates_state_and_returns_it():
    card_id = flashcard_store.add_flashcard("front", "back", "chunk-0")

    result = flashcard_store.review_flashcard(card_id, grade=4)

    assert result["id"] == card_id
    assert result["interval"] == 1  # first successful review
    assert result["repetitions"] == 1
    tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
    assert result["next_review_date"] == tomorrow


def test_review_flashcard_persists_across_connections():
    card_id = flashcard_store.add_flashcard("front", "back", "chunk-0")
    flashcard_store.review_flashcard(card_id, grade=4)

    # A fresh call opens its own connection - confirms the update was
    # actually committed to disk, not just held in the first connection.
    due = flashcard_store.get_due_flashcards(as_of="2999-01-01")
    reviewed = next(c for c in due if c["id"] == card_id)
    assert reviewed["repetitions"] == 1


def test_review_flashcard_raises_for_unknown_id():
    with pytest.raises(ValueError):
        flashcard_store.review_flashcard(999, grade=4)


def test_reset_db_clears_all_flashcards():
    flashcard_store.add_flashcard("front", "back", "chunk-0")
    flashcard_store.reset_db()

    assert flashcard_store.get_due_flashcards() == []
