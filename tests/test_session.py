"""
Concept 25 — unit tests for session.py's conversation-memory helpers.

Pure functions operating on plain lists/dicts - no LLM call, nothing to
mock. Complementary manual check: run spike_chat.py yourself and ask a
follow-up question to see this actually change retrieval/generation
end-to-end (not something pytest should do automatically).
"""

from __future__ import annotations

import pytest

from src.generation.session import add_turn, build_retrieval_query, format_history_for_prompt


# --- add_turn ---


def test_add_turn_appends_user_and_assistant_turns():
    history: list[dict] = []
    add_turn(history, "user", "How far is Proxima Centauri?")
    add_turn(history, "assistant", "About 4.24 light-years away.")

    assert history == [
        {"role": "user", "content": "How far is Proxima Centauri?"},
        {"role": "assistant", "content": "About 4.24 light-years away."},
    ]


def test_add_turn_rejects_invalid_role():
    with pytest.raises(ValueError):
        add_turn([], "system", "not a valid role here")


# --- build_retrieval_query ---


def test_build_retrieval_query_with_no_history_returns_question_unchanged():
    assert build_retrieval_query([], "What about the Moon?") == "What about the Moon?"


def test_build_retrieval_query_folds_in_the_last_user_question():
    history = [
        {"role": "user", "content": "How long is a day on Mars?"},
        {"role": "assistant", "content": "About 24 hours and 37 minutes."},
    ]
    query = build_retrieval_query(history, "What about the Moon?")

    assert "How long is a day on Mars?" in query
    assert "What about the Moon?" in query


def test_build_retrieval_query_only_folds_in_user_turns_not_assistant():
    history = [
        {"role": "user", "content": "How long is a day on Mars?"},
        {"role": "assistant", "content": "About 24 hours and 37 minutes."},
    ]
    query = build_retrieval_query(history, "And Venus?")

    assert "24 hours and 37 minutes" not in query


# --- format_history_for_prompt ---


def test_format_history_for_prompt_empty_history_returns_empty_string():
    assert format_history_for_prompt([]) == ""


def test_format_history_for_prompt_formats_role_and_content():
    history = [
        {"role": "user", "content": "How far is Proxima Centauri?"},
        {"role": "assistant", "content": "About 4.24 light-years away."},
    ]
    formatted = format_history_for_prompt(history)

    assert "User: How far is Proxima Centauri?" in formatted
    assert "Assistant: About 4.24 light-years away." in formatted


def test_format_history_for_prompt_limits_to_max_turns():
    # MAX_HISTORY_TURNS_FOR_PROMPT is 3 - a longer history should only show
    # the most recent 3 turns, not the whole conversation.
    history = [{"role": "user", "content": f"question {i}"} for i in range(10)]

    formatted = format_history_for_prompt(history)

    assert "question 9" in formatted  # most recent, kept
    assert "question 0" not in formatted  # oldest, dropped
