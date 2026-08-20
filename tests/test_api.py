"""
Concept 35 — tests for the FastAPI app (src/api/main.py).
Guardrail tests (rate limiting, /stats, input length caps) added Concept 39.

Every route is a thin wrapper (Concept 34 design), so these tests mock the
underlying functions at the src.api.main module boundary - same pattern
already used in test_quiz.py/test_flashcard.py (mock where a name is
imported into the module under test, not where it's originally defined).
No live LLM call, no real DB/embedding I/O - a pure API-layer test, same
"mock the LLM by default" convention as the rest of the project.

Concept 46 (HTTP Basic Auth) note: these tests bypass auth on purpose via a
FastAPI dependency_overrides swap below - they're testing route *logic*,
not the auth mechanism itself. The auth mechanism gets its own dedicated
tests in tests/test_api_auth.py, which deliberately do NOT use this bypass.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from src.api import main as api_main
from src.api import rate_limit
from src.features.quiz import QuizQuestion
from src.generation.structured_output import StructuredOutputError

client = TestClient(api_main.app)


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    # Every request in this file goes through the same rate-limit middleware
    # (Concept 39) - without resetting between tests, later tests in this
    # module would start getting real 429s once the window's cap is hit,
    # since TestClient requests all share one client identity.
    rate_limit.reset()
    yield
    rate_limit.reset()


@pytest.fixture(autouse=True)
def _bypass_auth():
    # See module docstring - this file tests route logic, not auth.
    api_main.app.dependency_overrides[api_main._verify_credentials] = lambda: None
    yield
    api_main.app.dependency_overrides.clear()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_stats_returns_llm_call_counts(monkeypatch):
    monkeypatch.setattr(
        api_main.llm_client, "get_call_counts", Mock(return_value={"groq": 3, "gemini": 0})
    )

    response = client.get("/stats")

    assert response.status_code == 200
    assert response.json() == {"llm_calls": {"groq": 3, "gemini": 0}}


def test_ask_rejects_a_question_over_the_length_cap():
    too_long = "a" * 501

    response = client.post("/ask", json={"question": too_long})

    assert response.status_code == 422


def test_ask_rejects_an_empty_question():
    response = client.post("/ask", json={"question": ""})

    assert response.status_code == 422


def test_quiz_rejects_a_topic_over_the_length_cap():
    too_long = "a" * 101

    response = client.post("/quiz", json={"topic": too_long})

    assert response.status_code == 422


def test_requests_beyond_the_rate_limit_get_429(monkeypatch):
    monkeypatch.setattr(api_main.llm_client, "get_call_counts", Mock(return_value={}))

    for _ in range(rate_limit.MAX_REQUESTS_PER_WINDOW):
        assert client.get("/health").status_code == 200

    response = client.get("/health")

    assert response.status_code == 429


# --- /ask ---


def test_ask_returns_answer_and_updated_history(monkeypatch):
    fake_chunks = [{"chunk_id": "mars-basics-0", "doc_id": "mars-basics", "text": "Mars is red."}]
    monkeypatch.setattr(api_main, "retrieve_configured", Mock(return_value=fake_chunks))
    monkeypatch.setattr(api_main, "generate", Mock(return_value="Mars is red. [mars-basics-0]"))

    response = client.post("/ask", json={"question": "Why is Mars red?"})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Mars is red. [mars-basics-0]"
    assert body["hallucinated_citations"] == []
    assert [t["role"] for t in body["history"]] == ["user", "assistant"]
    assert body["history"][0]["content"] == "Why is Mars red?"


def test_ask_with_no_retrieved_chunks_skips_the_llm_call(monkeypatch):
    monkeypatch.setattr(api_main, "retrieve_configured", Mock(return_value=[]))
    fake_generate = Mock()
    monkeypatch.setattr(api_main, "generate", fake_generate)

    response = client.post("/ask", json={"question": "What is the airspeed of a swallow?"})

    assert response.status_code == 200
    assert response.json()["answer"] == api_main.NO_CONTEXT_MESSAGE
    fake_generate.assert_not_called()


def test_ask_flags_hallucinated_citations(monkeypatch):
    fake_chunks = [{"chunk_id": "mars-basics-0", "doc_id": "mars-basics", "text": "Mars is red."}]
    monkeypatch.setattr(api_main, "retrieve_configured", Mock(return_value=fake_chunks))
    monkeypatch.setattr(api_main, "generate", Mock(return_value="Mars is red. [made-up-id]"))

    response = client.post("/ask", json={"question": "Why is Mars red?"})

    assert response.json()["hallucinated_citations"] == ["made-up-id"]


def test_ask_passes_prior_history_through(monkeypatch):
    fake_chunks = [{"chunk_id": "mars-basics-0", "doc_id": "mars-basics", "text": "Mars is red."}]
    monkeypatch.setattr(api_main, "retrieve_configured", Mock(return_value=fake_chunks))
    monkeypatch.setattr(api_main, "generate", Mock(return_value="Because of iron oxide."))

    prior_history = [
        {"role": "user", "content": "Tell me about Mars"},
        {"role": "assistant", "content": "Mars is the fourth planet."},
    ]
    response = client.post("/ask", json={"question": "Why is it red?", "history": prior_history})

    assert response.status_code == 200
    body = response.json()
    assert len(body["history"]) == 4  # 2 prior turns + this exchange


# --- /quiz ---


def test_quiz_returns_generated_question(monkeypatch):
    fake_quiz = QuizQuestion(
        question="What is Mars known as?",
        options=["Red Planet", "Blue Planet", "Green Planet", "Yellow Planet"],
        correct_index=0,
        explanation="Iron oxide gives it a reddish color.",
        source_chunk_id="mars-basics-0",
    )
    monkeypatch.setattr(api_main, "generate_quiz_question", Mock(return_value=fake_quiz))

    response = client.post("/quiz", json={"topic": "Mars"})

    assert response.status_code == 200
    assert response.json()["question"] == "What is Mars known as?"


def test_quiz_returns_404_when_topic_has_no_chunks(monkeypatch):
    monkeypatch.setattr(
        api_main, "generate_quiz_question", Mock(side_effect=ValueError("No chunks retrieved"))
    )

    response = client.post("/quiz", json={"topic": "underwater basket weaving"})

    assert response.status_code == 404


def test_quiz_returns_502_when_llm_output_never_validates(monkeypatch):
    monkeypatch.setattr(
        api_main, "generate_quiz_question", Mock(side_effect=StructuredOutputError("still invalid"))
    )

    response = client.post("/quiz", json={"topic": "Mars"})

    assert response.status_code == 502


# --- /flashcards ---


def test_create_flashcard_generates_and_persists(monkeypatch):
    from src.features.flashcard import Flashcard

    fake_card = Flashcard(
        front="What is Mars?", back="The fourth planet.", source_chunk_id="mars-basics-0"
    )
    monkeypatch.setattr(api_main, "generate_flashcard", Mock(return_value=fake_card))
    monkeypatch.setattr(api_main.flashcard_store, "add_flashcard", Mock(return_value=42))

    response = client.post("/flashcards", json={"topic": "Mars"})

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "id": 42,
        "front": "What is Mars?",
        "back": "The fourth planet.",
        "source_chunk_id": "mars-basics-0",
    }


def test_create_flashcard_returns_404_when_topic_has_no_chunks(monkeypatch):
    monkeypatch.setattr(
        api_main, "generate_flashcard", Mock(side_effect=ValueError("No chunks retrieved"))
    )

    response = client.post("/flashcards", json={"topic": "underwater basket weaving"})

    assert response.status_code == 404


def test_flashcards_due_returns_store_result(monkeypatch):
    fake_due = [{"id": 1, "front": "Q", "back": "A", "next_review_date": "2026-08-04"}]
    monkeypatch.setattr(api_main.flashcard_store, "get_due_flashcards", Mock(return_value=fake_due))

    response = client.get("/flashcards/due")

    assert response.status_code == 200
    assert response.json() == fake_due


def test_review_flashcard_returns_updated_state(monkeypatch):
    fake_result = {
        "id": 1,
        "ease_factor": 2.6,
        "interval": 1,
        "repetitions": 1,
        "next_review_date": "2026-08-05",
    }
    monkeypatch.setattr(
        api_main.flashcard_store, "review_flashcard", Mock(return_value=fake_result)
    )

    response = client.post("/flashcards/1/review", json={"grade": 5})

    assert response.status_code == 200
    assert response.json() == fake_result


def test_review_flashcard_returns_404_for_unknown_id(monkeypatch):
    monkeypatch.setattr(
        api_main.flashcard_store,
        "review_flashcard",
        Mock(side_effect=ValueError("No flashcard with id=999")),
    )

    response = client.post("/flashcards/999/review", json={"grade": 3})

    assert response.status_code == 404


def test_review_flashcard_rejects_out_of_range_grade():
    response = client.post("/flashcards/1/review", json={"grade": 9})

    assert response.status_code == 422


# --- /recommendations ---


def test_recommendations_returns_result(monkeypatch):
    fake_recs = [{"type": "uncovered_topic", "doc_id": "the-sun", "reason": "no flashcards yet"}]
    monkeypatch.setattr(api_main, "get_recommendations", Mock(return_value=fake_recs))

    response = client.get("/recommendations")

    assert response.status_code == 200
    assert response.json() == fake_recs
