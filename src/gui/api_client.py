"""
Track G, Concept 49 — thin `requests`-based client for the FastAPI app
(src/api/main.py). Deliberately dumb: no business logic here, just HTTP
calls that mirror each route's shape, same "thin wrapper" philosophy
already used for src/api/main.py itself (Concept 34 design note).

Every function takes `base_url` and `auth` explicitly rather than reading
.env internally - keeps this module pure and easy to unit test with
mocked `requests` calls (Concept 50), and keeps credential handling in
one place (streamlit_app.py's session state), not duplicated here.

Functions return the raw `requests.Response` for callers to branch on
status code - 401 (bad credentials), 404 (topic has no chunks), and 502
(LLM output never validated) all mean something different to the UI, so
flattening them into one exception type would lose information. The one
exception is connectivity failure itself (API unreachable/timed out),
which raises ApiUnreachable so the UI doesn't need a try/except around
every single call site.
"""

from __future__ import annotations

import requests

DEFAULT_TIMEOUT_SECONDS = 30

# Real-use feedback (Track I, Concept 65 follow-up): topic-driven views
# (Quiz, Flashcards, Ask) gave no hint about what the corpus actually
# covers, so a typo or off-corpus topic just silently returned "no content
# found." Curated by hand from data/licenses.md - the real source-doc list
# - rather than generated at runtime: there's no existing API route that
# lists topics/doc ids, and adding one just to power a GUI hint would be
# more machinery than a short, occasionally-updated constant here. Lives
# in api_client.py (not either GUI file) so Streamlit and Gradio show the
# exact same wording rather than two hand-copies drifting apart.
AVAILABLE_TOPICS = (
    "Mars, the Sun, Proxima Centauri, moon phases, light-year, black holes, "
    "exoplanets, the solar system, Saturn, galaxies, the Milky Way, Andromeda"
)
TOPIC_HINT = f"Topics with real corpus coverage: {AVAILABLE_TOPICS}."


class ApiUnreachable(Exception):
    """The API could not be reached at all (connection refused, DNS
    failure, timeout) - distinct from the API responding with an error
    status code, which callers handle by inspecting response.status_code."""


def _request(
    method: str, base_url: str, path: str, auth=None, **kwargs
) -> requests.Response:
    try:
        return requests.request(
            method,
            f"{base_url}{path}",
            auth=auth,
            timeout=DEFAULT_TIMEOUT_SECONDS,
            **kwargs,
        )
    except requests.exceptions.RequestException as exc:
        raise ApiUnreachable(f"Could not reach {base_url}{path}: {exc}") from exc


def check_health(base_url: str) -> bool:
    """No auth required - GET /health is deliberately open (Concept 46) so
    Render's own health check can poll it. Used here for the sidebar's
    persistent status dot; swallows ApiUnreachable since "can't reach it"
    and "reached it, unhealthy" both just mean "show red"."""
    try:
        response = _request("GET", base_url, "/health")
    except ApiUnreachable:
        return False
    return response.status_code == 200


def get_stats(base_url: str, auth: tuple[str, str]) -> requests.Response:
    """Also reused by the login screen: hitting a real protected route is
    how credentials actually get verified (200 = correct, 401 = wrong) -
    no separate login endpoint exists, and none is needed."""
    return _request("GET", base_url, "/stats", auth=auth)


def ask_question(
    base_url: str, auth: tuple[str, str], question: str, history: list[dict]
) -> requests.Response:
    """Track I, Concept 62 - POST /ask, the one route Streamlit never wired
    up. `history` is already in AskRequest.history's shape (a list of
    {"role": ..., "content": ...} dicts) - converting from whatever a
    caller's own chat-widget format looks like is the caller's job, same
    "keep this module dumb" boundary as every other function here."""
    return _request(
        "POST",
        base_url,
        "/ask",
        auth=auth,
        json={"question": question, "history": history},
    )


def generate_quiz(
    base_url: str, auth: tuple[str, str], topic: str
) -> requests.Response:
    return _request("POST", base_url, "/quiz", auth=auth, json={"topic": topic})


def generate_flashcard(
    base_url: str, auth: tuple[str, str], topic: str
) -> requests.Response:
    return _request("POST", base_url, "/flashcards", auth=auth, json={"topic": topic})


def get_due_flashcards(base_url: str, auth: tuple[str, str]) -> requests.Response:
    return _request("GET", base_url, "/flashcards/due", auth=auth)


def review_flashcard(
    base_url: str, auth: tuple[str, str], card_id: int, grade: int
) -> requests.Response:
    return _request(
        "POST",
        base_url,
        f"/flashcards/{card_id}/review",
        auth=auth,
        json={"grade": grade},
    )


def get_recommendations(base_url: str, auth: tuple[str, str]) -> requests.Response:
    return _request("GET", base_url, "/recommendations", auth=auth)
