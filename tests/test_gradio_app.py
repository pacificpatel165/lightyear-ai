"""
Track I, Concept 64 — tests for src/gui/gradio_app.py's callback logic.

Scope note: only the plain-Python callback functions get unit tests here
(do_login, do_ask, do_generate_quiz, ...) - build_app()'s `with gr.Blocks()`
wiring (component creation, .click() bindings) is left untested, same
convention as streamlit_app.py (docs/decisions.md), and for the same
reason: it's UI wiring, meaningfully verified by actually running the app,
not by instantiating a Blocks graph in a test. See gradio_app.py's own
module docstring for why the callback/wiring split exists at all here.

Every test mocks src.gui.api_client's functions directly (not
requests.request) since api_client.py already has its own full test suite
(tests/test_gui_api_client.py) covering the HTTP boundary - these tests
only need to confirm gradio_app.py's callbacks call the right api_client
function and translate its response correctly.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
import requests
from src.gui import gradio_app

AUTH = ("admin", "secret")


@pytest.fixture(autouse=True)
def _api_base_url(monkeypatch):
    """
    gradio_app._base_url() reads API_BASE_URL from the environment at call
    time (lazily, not at import - see gradio_app.py's own comment on why:
    a module-level require_env() would break test collection in CI, which
    has no .env at all). That lazy read still needs *some* value present
    when a callback actually runs, though - it was only ever set locally
    by .env being loaded, which doesn't exist in CI, so every callback
    test failed there with "API_BASE_URL not set" despite passing locally.
    Autouse so every test in this file gets a value without repeating this
    in each one.
    """
    monkeypatch.setenv("API_BASE_URL", "http://testserver")


def _fake_response(status_code: int, json_body=None) -> Mock:
    response = Mock(spec=requests.Response)
    response.status_code = status_code
    response.json.return_value = json_body if json_body is not None else {}
    return response


# --- do_login ---


def test_do_login_returns_auth_on_200(monkeypatch):
    monkeypatch.setattr(gradio_app.api_client, "get_stats", Mock(return_value=_fake_response(200)))

    auth, message = gradio_app.do_login("admin", "secret")

    assert auth == ("admin", "secret")
    assert message == "Logged in."


def test_do_login_returns_none_on_401(monkeypatch):
    monkeypatch.setattr(gradio_app.api_client, "get_stats", Mock(return_value=_fake_response(401)))

    auth, message = gradio_app.do_login("admin", "wrong")

    assert auth is None
    assert "Invalid" in message


def test_do_login_requires_both_fields():
    auth, message = gradio_app.do_login("", "")
    assert auth is None
    assert "Enter a username" in message


def test_do_login_handles_unreachable_api(monkeypatch):
    monkeypatch.setattr(
        gradio_app.api_client,
        "get_stats",
        Mock(side_effect=gradio_app.api_client.ApiUnreachable("boom")),
    )

    auth, message = gradio_app.do_login("admin", "secret")

    assert auth is None
    assert "Could not reach the API" in message


# --- do_ask ---


def test_do_ask_appends_answer_to_history(monkeypatch):
    monkeypatch.setattr(
        gradio_app.api_client,
        "ask_question",
        Mock(return_value=_fake_response(200, {"answer": "4.2 light-years", "history": []})),
    )

    history, cleared = gradio_app.do_ask(AUTH, "How far is Proxima Centauri?", [])

    assert history == [["How far is Proxima Centauri?", "4.2 light-years"]]
    assert cleared == ""


def test_do_ask_converts_chat_pairs_to_api_history(monkeypatch):
    mock_ask = Mock(return_value=_fake_response(200, {"answer": "ok", "history": []}))
    monkeypatch.setattr(gradio_app.api_client, "ask_question", mock_ask)

    gradio_app.do_ask(AUTH, "next question", [["first q", "first a"]])

    args, _ = mock_ask.call_args
    sent_history = args[3]
    assert sent_history == [
        {"role": "user", "content": "first q"},
        {"role": "assistant", "content": "first a"},
    ]


def test_do_ask_does_nothing_without_auth():
    history, cleared = gradio_app.do_ask(None, "question", [])
    assert history == []
    assert cleared == "question"


def test_do_ask_ignores_blank_question():
    history, cleared = gradio_app.do_ask(AUTH, "   ", [])
    assert history == []
    assert cleared == "   "


def test_do_ask_handles_unreachable_api(monkeypatch):
    monkeypatch.setattr(
        gradio_app.api_client,
        "ask_question",
        Mock(side_effect=gradio_app.api_client.ApiUnreachable("boom")),
    )

    history, cleared = gradio_app.do_ask(AUTH, "question", [])

    assert "Could not reach the API" in history[0][1]
    assert cleared == ""


# --- quiz ---


def test_do_generate_quiz_returns_question_and_state(monkeypatch):
    quiz_json = {
        "question": "How many moons does Mars have?",
        "options": ["1", "2", "3", "4"],
        "correct_index": 1,
        "explanation": "Mars has two moons: Phobos and Deimos.",
        "source_chunk_id": "mars-facts",
    }
    monkeypatch.setattr(
        gradio_app.api_client, "generate_quiz", Mock(return_value=_fake_response(200, quiz_json))
    )

    question_md, options, state, status = gradio_app.do_generate_quiz(AUTH, "Mars")

    assert question_md == quiz_json["question"]
    assert options == quiz_json["options"]
    assert state == quiz_json
    assert status == ""


def test_do_generate_quiz_requires_topic():
    question_md, options, state, status = gradio_app.do_generate_quiz(AUTH, "")
    assert state is None
    assert "Enter a topic" in status


def test_do_generate_quiz_handles_404(monkeypatch):
    monkeypatch.setattr(
        gradio_app.api_client, "generate_quiz", Mock(return_value=_fake_response(404))
    )

    _, _, state, status = gradio_app.do_generate_quiz(AUTH, "unknown-topic")

    assert state is None
    assert "No content found" in status


def test_do_submit_quiz_answer_correct():
    state = {
        "options": ["1", "2", "3"],
        "correct_index": 1,
        "explanation": "because.",
        "source_chunk_id": "src-1",
    }
    result = gradio_app.do_submit_quiz_answer(state, "2")
    assert "Correct" in result
    assert "src-1" in result


def test_do_submit_quiz_answer_incorrect():
    state = {
        "options": ["1", "2", "3"],
        "correct_index": 1,
        "explanation": "because.",
        "source_chunk_id": "src-1",
    }
    result = gradio_app.do_submit_quiz_answer(state, "1")
    assert "Not quite" in result
    assert "2" in result


def test_do_submit_quiz_answer_without_state():
    assert "Generate a quiz" in gradio_app.do_submit_quiz_answer(None, "1")


# --- flashcards ---


def test_do_create_flashcard_formats_card(monkeypatch):
    card = {"id": 3, "front": "Q", "back": "A", "source_chunk_id": "mars-facts"}
    monkeypatch.setattr(
        gradio_app.api_client, "generate_flashcard", Mock(return_value=_fake_response(200, card))
    )

    result = gradio_app.do_create_flashcard(AUTH, "Mars")

    assert "Q" in result and "A" in result and "#3" in result


def test_do_load_due_flashcards_returns_labels_and_state(monkeypatch):
    due = [{"id": 1, "front": "Q1", "back": "A1"}, {"id": 2, "front": "Q2", "back": "A2"}]
    monkeypatch.setattr(
        gradio_app.api_client, "get_due_flashcards", Mock(return_value=_fake_response(200, due))
    )

    labels, state, status = gradio_app.do_load_due_flashcards(AUTH)

    assert labels == ["#1 - Q1", "#2 - Q2"]
    assert state == due
    assert status == ""


def test_do_load_due_flashcards_empty(monkeypatch):
    monkeypatch.setattr(
        gradio_app.api_client, "get_due_flashcards", Mock(return_value=_fake_response(200, []))
    )

    labels, state, status = gradio_app.do_load_due_flashcards(AUTH)

    assert labels == []
    assert "No flashcards due" in status


def test_do_reveal_flashcard_finds_matching_card():
    due = [{"id": 1, "front": "Q1", "back": "A1"}]
    result = gradio_app.do_reveal_flashcard("#1 - Q1", due)
    assert "A1" in result


def test_do_reveal_flashcard_no_selection():
    assert gradio_app.do_reveal_flashcard(None, []) == ""


def test_do_grade_flashcard_submits_review(monkeypatch):
    due = [{"id": 1, "front": "Q1", "back": "A1"}]
    mock_review = Mock(return_value=_fake_response(200, {"next_review_date": "2026-08-25"}))
    monkeypatch.setattr(gradio_app.api_client, "review_flashcard", mock_review)

    result = gradio_app.do_grade_flashcard(AUTH, "#1 - Q1", due, "4")

    args, _ = mock_review.call_args
    assert args[2] == 1  # card_id
    assert args[3] == 4  # grade, coerced to int
    assert "2026-08-25" in result


def test_do_grade_flashcard_requires_selection():
    result = gradio_app.do_grade_flashcard(AUTH, None, [], "4")
    assert "Load and pick" in result


def test_do_grade_flashcard_requires_grade():
    due = [{"id": 1, "front": "Q1", "back": "A1"}]
    result = gradio_app.do_grade_flashcard(AUTH, "#1 - Q1", due, None)
    assert "Choose a grade" in result


# --- recommendations & stats ---


def test_do_recommendations_formats_mixed_types(monkeypatch):
    recs = [
        {"type": "uncovered_topic", "doc_id": "black-holes", "reason": "never studied"},
        {"type": "overdue_review", "flashcard_id": 1, "front": "Q1", "reason": "overdue"},
    ]
    monkeypatch.setattr(
        gradio_app.api_client, "get_recommendations", Mock(return_value=_fake_response(200, recs))
    )

    result = gradio_app.do_recommendations(AUTH)

    assert "black-holes" in result
    assert "Q1" in result


def test_do_recommendations_empty(monkeypatch):
    monkeypatch.setattr(
        gradio_app.api_client, "get_recommendations", Mock(return_value=_fake_response(200, []))
    )

    assert "No recommendations" in gradio_app.do_recommendations(AUTH)


def test_do_stats_formats_call_counts(monkeypatch):
    monkeypatch.setattr(
        gradio_app.api_client,
        "get_stats",
        Mock(return_value=_fake_response(200, {"llm_calls": {"groq": 3, "gemini": 0}})),
    )

    result = gradio_app.do_stats(AUTH)

    assert "groq" in result and "3" in result


def test_do_stats_requires_auth():
    assert "Log in first" in gradio_app.do_stats(None)


# --- shared error formatting ---


def test_error_message_rate_limited():
    message = gradio_app._error_message(_fake_response(429), "Asking")
    assert "too many requests" in message


def test_error_message_unauthorized():
    message = gradio_app._error_message(_fake_response(401), "Asking")
    assert "credentials were rejected" in message


def test_error_message_generic_with_detail():
    response = _fake_response(500, {"detail": "boom"})
    message = gradio_app._error_message(response, "Asking")
    assert "500" in message and "boom" in message


# --- public sharing (Track I, Concept 65) ---


def test_share_enabled_defaults_false_when_unset(monkeypatch):
    monkeypatch.delenv("GRADIO_SHARE", raising=False)
    assert gradio_app._share_enabled() is False


def test_share_enabled_true_for_truthy_values(monkeypatch):
    for value in ["1", "true", "True", "yes", "on"]:
        monkeypatch.setenv("GRADIO_SHARE", value)
        assert gradio_app._share_enabled() is True, f"expected True for {value!r}"


def test_share_enabled_false_for_other_values(monkeypatch):
    monkeypatch.setenv("GRADIO_SHARE", "nah")
    assert gradio_app._share_enabled() is False


def test_server_name_defaults_to_localhost_when_unset(monkeypatch):
    monkeypatch.delenv("GRADIO_SERVER_NAME", raising=False)
    assert gradio_app._server_name() == "127.0.0.1"


def test_server_name_reads_env_override(monkeypatch):
    monkeypatch.setenv("GRADIO_SERVER_NAME", "0.0.0.0")
    assert gradio_app._server_name() == "0.0.0.0"
