"""
FastAPI app (Track F, Concept 35; guardrails added Concept 39) — thin HTTP
wrapper around the pipeline.

Per the Concept 34 design checkpoint (docs/decisions.md): every route just
calls existing src/generation and src/features functions, no new business
logic lives here. Route handlers are synchronous on purpose — the
underlying Groq/Gemini clients and SQLite calls are already sync, and
FastAPI runs sync handlers in a threadpool automatically, so there is
nothing async buys us here.

Guardrails (Concept 39, per the Concept 38 design checkpoint):
  - Request logging: one line per request (method, path, status, duration)
    via the http middleware below.
  - Rate limiting: src/api/rate_limit.py, a hand-rolled in-memory fixed
    window (not a library - the point is understanding the mechanism).
  - Input sanitization: basic length caps on free-text fields
    (AskRequest.question, TopicRequest.topic), not full prompt-injection
    defense - see docs/decisions.md for the scope call.
  - Cost/quota tracking: /stats exposes src/generation/llm_client.py's
    real-call counters.

Auth (Concept 46 - added after the real Render deploy went live and became
a genuinely public URL sitting in front of a personal Groq/Gemini API key):
  - HTTP Basic Auth on every route except /health (Render's own health
    check polls /health with no credentials - it must stay open or Render
    would report the service unhealthy and stop routing to it).
  - Deliberately NOT a per-user account system - single shared admin
    credential (ADMIN_USERNAME/ADMIN_PASSWORD, via src/utils/env.py's
    require_env(), same as every other secret in this project). This is a
    single-user demo, not a multi-tenant product - see docs/decisions.md
    for why this supersedes the Concept 34 "no auth for v1" call rather
    than layering something heavier (OAuth, per-key quotas) on top of it.
  - The rate limiter alone was not enough: at 10 req/60s per IP, a single
    unauthenticated caller hammering the limit could exhaust an entire day's
    Groq free-tier quota by itself - originally in 24h against
    llama-3.1-8b-instant's 14,400/day, now in under 2h against
    openai/gpt-oss-20b's 1,000/day (Concept 59) - an even stronger argument
    for auth than when this guardrail was first added.

Run locally with:
    uv run uvicorn src.api.main:app --reload
Interactive docs (auto-generated from these Pydantic models) at /docs.
Basic Auth applies to /docs' "Try it out" calls too, since those hit the
same protected routes - ADMIN_USERNAME/ADMIN_PASSWORD must be set locally
(see .env.example) or every protected call returns 401.
"""

from __future__ import annotations

import logging
import secrets
import time

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

from src.api import rate_limit
from src.features import flashcard_store
from src.features.flashcard import generate_flashcard
from src.features.quiz import QuizQuestion, generate_quiz_question
from src.features.recommendations import get_recommendations
from src.generation import llm_client
from src.generation.llm_client import generate
from src.generation.prompt import NO_CONTEXT_MESSAGE, build_prompt, validate_citations
from src.generation.session import add_turn, build_retrieval_query, format_history_for_prompt
from src.generation.structured_output import StructuredOutputError
from src.retrieval.retriever import retrieve_configured
from src.utils.env import require_env
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)
configure_logging()

app = FastAPI(title="LightYear AI", version="0.1.0")

_security = HTTPBasic()


def _verify_credentials(credentials: HTTPBasicCredentials = Depends(_security)) -> None:
    """Concept 46 guardrail - shared admin credential, checked with a constant-time
    compare (secrets.compare_digest) so response timing can't leak how many
    characters matched."""
    correct_username = require_env("ADMIN_USERNAME")
    correct_password = require_env("ADMIN_PASSWORD")

    username_ok = secrets.compare_digest(credentials.username, correct_username)
    password_ok = secrets.compare_digest(credentials.password, correct_password)

    if not (username_ok and password_ok):
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )


# Every route except /health lives on this router - grouping the auth
# dependency here (rather than repeating dependencies=[...] on each route)
# means a new route added later is protected by default, not by remembering
# to add auth to it individually.
protected = APIRouter(dependencies=[Depends(_verify_credentials)])


@app.middleware("http")
async def _log_and_rate_limit(request: Request, call_next):
    client_id = request.client.host if request.client else "unknown"

    if not rate_limit.is_allowed(client_id):
        logger.warning("Rate limited: %s %s from %s", request.method, request.url.path, client_id)
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many requests - try again shortly."},
        )

    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000

    logger.info(
        "%s %s -> %d (%.1fms)", request.method, request.url.path, response.status_code, duration_ms
    )
    return response


# --- request/response models ---
# Reuses existing Pydantic models (QuizQuestion, and Flashcard indirectly via
# generate_flashcard) as response schemas where they already exist - see
# the Concept 34 design note on why that's not duplicated work.


class Turn(BaseModel):
    role: str
    content: str


class AskRequest(BaseModel):
    # max_length is basic input hygiene (Concept 39), not prompt-injection
    # defense - see the Concept 38 design checkpoint in docs/decisions.md.
    question: str = Field(min_length=1, max_length=500)
    history: list[Turn] = Field(default_factory=list)


class AskResponse(BaseModel):
    answer: str
    history: list[Turn]
    hallucinated_citations: list[str]


class TopicRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=100)


class FlashcardResponse(BaseModel):
    id: int
    front: str
    back: str
    source_chunk_id: str


class ReviewRequest(BaseModel):
    grade: int = Field(ge=0, le=5)


# --- routes ---


@app.get("/health")
def health() -> dict:
    # Deliberately NOT on the `protected` router - Render's health check
    # polls this with no credentials, so it must stay open (Concept 46).
    return {"status": "ok"}


@protected.get("/stats")
def stats() -> dict:
    """Quota/cost visibility (Concept 39) - real LLM calls per provider, this process only."""
    return {"llm_calls": llm_client.get_call_counts()}


@protected.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    history = [turn.model_dump() for turn in request.history]

    retrieval_query = build_retrieval_query(history, request.question)
    chunks = retrieve_configured(retrieval_query, top_k=3)

    if not chunks:
        answer = NO_CONTEXT_MESSAGE
        hallucinated: list[str] = []
    else:
        history_text = format_history_for_prompt(history)
        prompt = build_prompt(request.question, chunks, history_text=history_text)
        answer = generate(prompt)
        hallucinated = validate_citations(answer, chunks)

    add_turn(history, "user", request.question)
    add_turn(history, "assistant", answer)

    return AskResponse(answer=answer, history=history, hallucinated_citations=hallucinated)


@protected.post("/quiz", response_model=QuizQuestion)
def quiz(request: TopicRequest) -> QuizQuestion:
    try:
        return generate_quiz_question(request.topic)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StructuredOutputError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@protected.post("/flashcards", response_model=FlashcardResponse)
def create_flashcard(request: TopicRequest) -> FlashcardResponse:
    try:
        card = generate_flashcard(request.topic)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StructuredOutputError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    card_id = flashcard_store.add_flashcard(card.front, card.back, card.source_chunk_id)
    return FlashcardResponse(
        id=card_id, front=card.front, back=card.back, source_chunk_id=card.source_chunk_id
    )


@protected.get("/flashcards/due")
def flashcards_due() -> list[dict]:
    return flashcard_store.get_due_flashcards()


@protected.post("/flashcards/{card_id}/review")
def review_flashcard(card_id: int, request: ReviewRequest) -> dict:
    try:
        return flashcard_store.review_flashcard(card_id, request.grade)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@protected.get("/recommendations")
def recommendations() -> list[dict]:
    return get_recommendations()


# Registered last so every route above is defined on `protected` before it's
# mounted onto the app.
app.include_router(protected)
