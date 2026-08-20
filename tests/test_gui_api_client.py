"""
Track G, Concept 50 — tests for src/gui/api_client.py.

Scope note: only api_client.py gets unit tests here. streamlit_app.py is
UI-rendering code tied to Streamlit's script-rerun model and
st.session_state - genuinely harder to test meaningfully without pulling
in Streamlit's AppTest framework, which felt like more machinery than this
single-user local tool's rendering layer warrants (same "skip work with no
real learning payoff" stance as the Concept 34/39 scope cuts). It stays
manually verified against a running API, same as every prior "clicked
through it myself" checkpoint in this project (most recently: the three
real bugs found on Concept 49's first live run).

Every test mocks `requests.request` (the one call api_client.py's
_request() makes) instead of hitting a real API - no live network
dependency, same "mock the boundary by default" convention as the rest of
the test suite (see CLAUDE.md).
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
import requests
from src.gui import api_client

BASE_URL = "http://localhost:8000"
AUTH = ("admin", "secret")


def _fake_response(status_code: int, json_body=None) -> Mock:
    response = Mock(spec=requests.Response)
    response.status_code = status_code
    response.json.return_value = json_body if json_body is not None else {}
    return response


# --- topic hint (shared by both GUIs) ---


def test_topic_hint_includes_available_topics():
    # Regression guard: TOPIC_HINT is derived from AVAILABLE_TOPICS, not a
    # separate hand-typed string - this catches the two silently drifting
    # apart if a future edit changes one without the other.
    assert api_client.AVAILABLE_TOPICS in api_client.TOPIC_HINT


# --- connectivity ---


def test_request_raises_api_unreachable_on_connection_error(monkeypatch):
    monkeypatch.setattr(
        api_client.requests,
        "request",
        Mock(side_effect=requests.exceptions.ConnectionError("boom")),
    )

    with pytest.raises(api_client.ApiUnreachable):
        api_client.get_stats(BASE_URL, AUTH)


def test_check_health_returns_true_on_200(monkeypatch):
    monkeypatch.setattr(api_client.requests, "request", Mock(return_value=_fake_response(200)))

    assert api_client.check_health(BASE_URL) is True


def test_check_health_returns_false_on_non_200(monkeypatch):
    monkeypatch.setattr(api_client.requests, "request", Mock(return_value=_fake_response(503)))

    assert api_client.check_health(BASE_URL) is False


def test_check_health_returns_false_when_unreachable(monkeypatch):
    monkeypatch.setattr(
        api_client.requests, "request", Mock(side_effect=requests.exceptions.Timeout("slow"))
    )

    assert api_client.check_health(BASE_URL) is False


def test_check_health_sends_no_auth(monkeypatch):
    mock_request = Mock(return_value=_fake_response(200))
    monkeypatch.setattr(api_client.requests, "request", mock_request)

    api_client.check_health(BASE_URL)

    _, kwargs = mock_request.call_args
    assert kwargs["auth"] is None


# --- each route: method, path, auth, payload ---


def test_get_stats_sends_get_with_auth(monkeypatch):
    mock_request = Mock(return_value=_fake_response(200, {"llm_calls": {"groq": 0, "gemini": 0}}))
    monkeypatch.setattr(api_client.requests, "request", mock_request)

    response = api_client.get_stats(BASE_URL, AUTH)

    args, kwargs = mock_request.call_args
    assert args[0] == "GET"
    assert args[1] == f"{BASE_URL}/stats"
    assert kwargs["auth"] == AUTH
    assert response.status_code == 200


def test_generate_quiz_sends_post_with_topic(monkeypatch):
    mock_request = Mock(return_value=_fake_response(200))
    monkeypatch.setattr(api_client.requests, "request", mock_request)

    api_client.generate_quiz(BASE_URL, AUTH, "Mars")

    args, kwargs = mock_request.call_args
    assert args[0] == "POST"
    assert args[1] == f"{BASE_URL}/quiz"
    assert kwargs["auth"] == AUTH
    assert kwargs["json"] == {"topic": "Mars"}


def test_generate_flashcard_sends_post_with_topic(monkeypatch):
    mock_request = Mock(return_value=_fake_response(200))
    monkeypatch.setattr(api_client.requests, "request", mock_request)

    api_client.generate_flashcard(BASE_URL, AUTH, "Mars")

    args, kwargs = mock_request.call_args
    assert args[0] == "POST"
    assert args[1] == f"{BASE_URL}/flashcards"
    assert kwargs["json"] == {"topic": "Mars"}


def test_get_due_flashcards_sends_get(monkeypatch):
    mock_request = Mock(return_value=_fake_response(200, []))
    monkeypatch.setattr(api_client.requests, "request", mock_request)

    api_client.get_due_flashcards(BASE_URL, AUTH)

    args, kwargs = mock_request.call_args
    assert args[0] == "GET"
    assert args[1] == f"{BASE_URL}/flashcards/due"
    assert kwargs["auth"] == AUTH


def test_review_flashcard_sends_post_with_grade(monkeypatch):
    mock_request = Mock(return_value=_fake_response(200))
    monkeypatch.setattr(api_client.requests, "request", mock_request)

    api_client.review_flashcard(BASE_URL, AUTH, 7, 4)

    args, kwargs = mock_request.call_args
    assert args[0] == "POST"
    assert args[1] == f"{BASE_URL}/flashcards/7/review"
    assert kwargs["json"] == {"grade": 4}


def test_get_recommendations_sends_get(monkeypatch):
    mock_request = Mock(return_value=_fake_response(200, []))
    monkeypatch.setattr(api_client.requests, "request", mock_request)

    api_client.get_recommendations(BASE_URL, AUTH)

    args, kwargs = mock_request.call_args
    assert args[0] == "GET"
    assert args[1] == f"{BASE_URL}/recommendations"
    assert kwargs["auth"] == AUTH


def test_ask_question_sends_post_with_question_and_history(monkeypatch):
    mock_request = Mock(
        return_value=_fake_response(
            200, {"answer": "42 ly", "history": [], "hallucinated_citations": []}
        )
    )
    monkeypatch.setattr(api_client.requests, "request", mock_request)
    history = [{"role": "user", "content": "How far is Mars?"}]

    api_client.ask_question(BASE_URL, AUTH, "How far is Proxima Centauri?", history)

    args, kwargs = mock_request.call_args
    assert args[0] == "POST"
    assert args[1] == f"{BASE_URL}/ask"
    assert kwargs["auth"] == AUTH
    assert kwargs["json"] == {"question": "How far is Proxima Centauri?", "history": history}


def test_every_call_uses_the_default_timeout(monkeypatch):
    mock_request = Mock(return_value=_fake_response(200))
    monkeypatch.setattr(api_client.requests, "request", mock_request)

    api_client.get_stats(BASE_URL, AUTH)

    _, kwargs = mock_request.call_args
    assert kwargs["timeout"] == api_client.DEFAULT_TIMEOUT_SECONDS
