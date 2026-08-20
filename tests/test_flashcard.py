"""
Concept 30 — unit tests for flashcard extraction (generate_flashcard).

retrieve_configured() and generate_structured() are both mocked - same
approach as test_quiz.py, since both are already covered by their own
modules' tests.
"""

from __future__ import annotations

import logging
from unittest.mock import Mock

import pytest
from src.features import flashcard
from src.features.flashcard import Flashcard, generate_flashcard

SAMPLE_CHUNKS = [
    {
        "chunk_id": "mars-basics-0",
        "doc_id": "mars-basics",
        "text": "Mars has two moons, Phobos and Deimos.",
    },
]

VALID_CARD = Flashcard(
    front="How many moons does Mars have?",
    back="Two - Phobos and Deimos.",
    source_chunk_id="mars-basics-0",
)


def test_generate_flashcard_raises_when_no_chunks_retrieved(monkeypatch):
    monkeypatch.setattr(flashcard, "retrieve_configured", Mock(return_value=[]))
    mock_generate_structured = Mock()
    monkeypatch.setattr(flashcard, "generate_structured", mock_generate_structured)

    with pytest.raises(ValueError):
        generate_flashcard("some empty topic")

    mock_generate_structured.assert_not_called()


def test_generate_flashcard_returns_the_generated_card(monkeypatch):
    monkeypatch.setattr(flashcard, "retrieve_configured", Mock(return_value=SAMPLE_CHUNKS))
    monkeypatch.setattr(flashcard, "generate_structured", Mock(return_value=VALID_CARD))

    result = generate_flashcard("Mars")

    assert result == VALID_CARD


def test_generate_flashcard_logs_warning_for_unknown_source_chunk_id(monkeypatch, caplog):
    bad_card = VALID_CARD.model_copy(update={"source_chunk_id": "fake-chunk-99"})
    monkeypatch.setattr(flashcard, "retrieve_configured", Mock(return_value=SAMPLE_CHUNKS))
    monkeypatch.setattr(flashcard, "generate_structured", Mock(return_value=bad_card))

    with caplog.at_level(logging.WARNING):
        generate_flashcard("Mars")

    assert "unknown chunk id" in caplog.text.lower()
