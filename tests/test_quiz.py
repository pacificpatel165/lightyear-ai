"""
Concept 28 — unit tests for quiz generation.

retrieve_configured() and generate_structured() are both mocked here - this
file is about quiz.py's own logic (retrieval integration, the no-context
guard, unknown-citation detection), not live retrieval or LLM behavior,
both already covered by their own modules' tests (test_retrieval.py,
test_structured_output.py).
"""

from __future__ import annotations

import logging
from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from src.features import quiz
from src.features.quiz import QuizQuestion, generate_quiz_question

SAMPLE_CHUNKS = [
    {
        "chunk_id": "mars-basics-0",
        "doc_id": "mars-basics",
        "text": "Mars has two moons, Phobos and Deimos.",
    },
]

VALID_QUIZ = QuizQuestion(
    question="How many moons does Mars have?",
    options=["1", "2", "3", "4"],
    correct_index=1,
    explanation="Mars has two moons, Phobos and Deimos.",
    source_chunk_id="mars-basics-0",
)


# --- generate_quiz_question ---


def test_generate_quiz_question_raises_when_no_chunks_retrieved(monkeypatch):
    monkeypatch.setattr(quiz, "retrieve_configured", Mock(return_value=[]))
    mock_generate_structured = Mock()
    monkeypatch.setattr(quiz, "generate_structured", mock_generate_structured)

    with pytest.raises(ValueError):
        generate_quiz_question("some empty topic")

    mock_generate_structured.assert_not_called()


def test_generate_quiz_question_returns_the_generated_quiz(monkeypatch):
    monkeypatch.setattr(quiz, "retrieve_configured", Mock(return_value=SAMPLE_CHUNKS))
    monkeypatch.setattr(quiz, "generate_structured", Mock(return_value=VALID_QUIZ))

    result = generate_quiz_question("Mars")

    assert result == VALID_QUIZ


def test_generate_quiz_question_logs_warning_for_unknown_source_chunk_id(monkeypatch, caplog):
    bad_quiz = VALID_QUIZ.model_copy(update={"source_chunk_id": "fake-chunk-99"})
    monkeypatch.setattr(quiz, "retrieve_configured", Mock(return_value=SAMPLE_CHUNKS))
    monkeypatch.setattr(quiz, "generate_structured", Mock(return_value=bad_quiz))

    with caplog.at_level(logging.WARNING):
        generate_quiz_question("Mars")

    assert "unknown chunk id" in caplog.text.lower()


# --- QuizQuestion schema validation ---


def test_quiz_question_rejects_wrong_option_count():
    with pytest.raises(ValidationError):
        QuizQuestion(
            question="?",
            options=["only one option"],
            correct_index=0,
            explanation="...",
            source_chunk_id="x",
        )


def test_quiz_question_rejects_out_of_range_correct_index():
    with pytest.raises(ValidationError):
        QuizQuestion(
            question="?",
            options=["a", "b", "c", "d"],
            correct_index=4,
            explanation="...",
            source_chunk_id="x",
        )
