"""
Track G, Concept 49 — Streamlit GUI for LightYear AI.

Per the Concept 48 design checkpoint (docs/decisions.md): this app is a
real HTTP client of the FastAPI app (src/api/main.py), not a shortcut that
calls src/features/src/generation functions in-process. That was a
deliberate clean-architecture-over-performance choice for a non-commercial,
single-user tool - it means the API (local uvicorn, or the live Render
deploy) must be running, and it means this file talks to it exactly the
way `curl` or any other real client would, including Basic Auth on every
protected route (Concept 46).

Run locally with:
    uv run streamlit run src/gui/streamlit_app.py

Requires .env to have API_BASE_URL set (see .env.example) - defaults to
the local API, can be pointed at the live Render deploy instead.
"""

from __future__ import annotations

import logging
import time

import requests
import streamlit as st
from dotenv import load_dotenv
from src.gui import api_client
from src.utils.env import require_env
from src.utils.logging_config import configure_logging

load_dotenv()
configure_logging()
logger = logging.getLogger(__name__)

API_BASE_URL = require_env("API_BASE_URL")

# Streamlit reruns the whole script on every interaction (button click, radio
# change, etc.), so a naive check_health() call in the sidebar would hit
# GET /health on every single rerun - competing with real feature calls
# against the same MAX_REQUESTS_PER_WINDOW=10-per-60s limit (Concept 39/46)
# and eating into the small number of real requests a user can make.
# Caching the result in session_state and only re-checking every N seconds
# keeps the dot reasonably live without burning a request per rerun.
HEALTH_CHECK_INTERVAL_SECONDS = 30


def get_health_status() -> bool:
    now = time.monotonic()
    last_checked = st.session_state.get("health_checked_at", 0.0)
    if now - last_checked >= HEALTH_CHECK_INTERVAL_SECONDS:
        st.session_state["health_status"] = api_client.check_health(API_BASE_URL)
        st.session_state["health_checked_at"] = now
    return st.session_state.get("health_status", False)


st.set_page_config(page_title="LightYear AI", page_icon="\U0001f52d")  # telescope


def show_api_error(response: requests.Response, action: str) -> None:
    """
    Shared error renderer so every view gives the same, useful message
    instead of a bare status code - `action` reads naturally as "{action}
    failed: ..." (e.g. "Generating a quiz failed: ...").

    429 gets special handling: the API's rate limiter (Concept 39/46,
    MAX_REQUESTS_PER_WINDOW=10 per WINDOW_SECONDS=60) resets on a fixed
    60-second window, not a rolling one, so "wait 10 seconds" would
    sometimes be wrong - "wait under a minute" is the honest answer. It's
    a deliberate guardrail against quota abuse, not a bug, so the message
    says why rather than just what.
    """
    if response.status_code == 429:
        st.warning(
            f"{action} was blocked - too many requests in the last minute. "
            "This API allows a limited number of calls per minute across "
            "every view in this app, to protect real LLM quota from being "
            "burned through by accident. Wait under a minute, then try again."
        )
        return

    if response.status_code == 401:
        st.error("Your session's credentials were rejected. Log out and log back in.")
        return

    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = None

    message = f"{action} failed ({response.status_code})."
    if detail:
        message += f" {detail}"
    st.error(message)


def render_login() -> None:
    st.title("LightYear AI")
    st.caption("Sign in with your admin credentials to continue.")

    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")

    if submitted:
        try:
            response = api_client.get_stats(API_BASE_URL, auth=(username, password))
        except api_client.ApiUnreachable:
            st.error(f"Could not reach the API at {API_BASE_URL}. Is it running?")
        else:
            if response.status_code == 200:
                st.session_state["authed"] = True
                st.session_state["credentials"] = (username, password)
                st.rerun()
            else:
                st.error("Invalid username or password.")

    # Halts the script here whenever we're not authenticated - nothing
    # below this function ever runs for an unauthenticated session.
    st.stop()


def render_ask(auth: tuple[str, str]) -> None:
    """Real-use feedback: this view didn't exist at all - Streamlit was
    the one GUI without a way to exercise POST /ask, the core RAG route,
    even though Gradio (Track I) has had a chat tab for it since Concept
    62. Uses Streamlit's native st.chat_message/st.chat_input rather than
    a plain text_input/button pair, since a multi-turn conversation is
    exactly what those widgets are for.

    Session state holds the *API's own* returned history (AskResponse.history,
    already updated with both the new user and assistant turns) rather than
    building it up manually client-side - one source of truth, no risk of
    the client's copy drifting from what the server actually recorded.
    """
    st.header("Ask")
    st.caption(api_client.TOPIC_HINT)

    history: list[dict] = st.session_state.setdefault("ask_history", [])

    for turn in history:
        with st.chat_message(turn["role"]):
            st.markdown(turn["content"])

    question = st.chat_input("Ask a question about astronomy...")
    if not question:
        return

    with st.chat_message("user"):
        st.markdown(question)

    try:
        response = api_client.ask_question(API_BASE_URL, auth, question, history)
    except api_client.ApiUnreachable:
        st.error(f"Could not reach the API at {API_BASE_URL}.")
        return

    if response.status_code != 200:
        show_api_error(response, "Asking")
        return

    body = response.json()
    st.session_state["ask_history"] = body["history"]
    with st.chat_message("assistant"):
        st.markdown(body["answer"])
        if body.get("hallucinated_citations"):
            st.caption(
                f"⚠ Unverified citation(s): {', '.join(body['hallucinated_citations'])}"
            )


def render_quiz(auth: tuple[str, str]) -> None:
    st.header("Quiz")
    # A hint this long doesn't work as a text_input placeholder - it gets
    # visually truncated and disappears the moment the field has focus or
    # text in it. st.caption() stays visible the whole time, same as
    # Gradio's gr.Markdown(TOPIC_HINT_MD) equivalent - both GUIs render the
    # exact same api_client.TOPIC_HINT string, no wording drift.
    st.caption(api_client.TOPIC_HINT)
    topic = st.text_input("Topic", placeholder="e.g. Mars, black holes")

    if st.button("Generate quiz", disabled=not topic):
        try:
            response = api_client.generate_quiz(API_BASE_URL, auth, topic)
        except api_client.ApiUnreachable:
            st.error(f"Could not reach the API at {API_BASE_URL}.")
        else:
            if response.status_code == 200:
                st.session_state["quiz"] = response.json()
                st.session_state["quiz_submitted"] = False
                st.session_state.pop("quiz_choice", None)  # don't carry over the last pick
            elif response.status_code == 404:
                st.warning(f"No content found for '{topic}' - try a different topic.")
                st.session_state.pop("quiz", None)
            else:
                show_api_error(response, "Generating a quiz")
                st.session_state.pop("quiz", None)

    quiz = st.session_state.get("quiz")
    if not quiz:
        return

    st.subheader(quiz["question"])
    selected = st.radio("Choose an answer", quiz["options"], key="quiz_choice", index=None)

    if st.button("Submit answer", disabled=selected is None):
        st.session_state["quiz_submitted"] = True

    if st.session_state.get("quiz_submitted") and selected is not None:
        correct = quiz["options"][quiz["correct_index"]]
        if selected == correct:
            st.success(f"Correct. {quiz['explanation']}")
        else:
            st.error(f"Not quite - the correct answer is: {correct}. {quiz['explanation']}")
        st.caption(f"Source: {quiz['source_chunk_id']}")


def render_flashcards(auth: tuple[str, str]) -> None:
    st.header("Flashcards")
    st.caption(api_client.TOPIC_HINT)
    topic = st.text_input(
        "Topic", placeholder="e.g. Mars, black holes", key="flashcard_topic"
    )

    if st.button("Generate flashcard", disabled=not topic):
        try:
            response = api_client.generate_flashcard(API_BASE_URL, auth, topic)
        except api_client.ApiUnreachable:
            st.error(f"Could not reach the API at {API_BASE_URL}.")
        else:
            if response.status_code == 200:
                st.session_state["flashcard"] = response.json()
            elif response.status_code == 404:
                st.warning(f"No content found for '{topic}' - try a different topic.")
            else:
                show_api_error(response, "Generating a flashcard")

    card = st.session_state.get("flashcard")
    if card:
        st.markdown(f"**Front:** {card['front']}")
        st.markdown(f"**Back:** {card['back']}")
        st.caption(f"Saved as flashcard #{card['id']} - source: {card['source_chunk_id']}")


def render_review(auth: tuple[str, str]) -> None:
    st.header("Review")
    try:
        response = api_client.get_due_flashcards(API_BASE_URL, auth)
    except api_client.ApiUnreachable:
        st.error(f"Could not reach the API at {API_BASE_URL}.")
        return

    if response.status_code != 200:
        show_api_error(response, "Loading due flashcards")
        return

    due = response.json()
    if not due:
        st.info("No flashcards due for review right now.")
        return

    for card in due:
        with st.expander(card["front"]):
            st.markdown(f"**Back:** {card['back']}")
            st.caption(
                "Grade yourself 0 (no idea) to 5 (perfect recall) - SM-2 schedules the next review."
            )
            cols = st.columns(6)
            for grade, col in zip(range(6), cols):
                if col.button(str(grade), key=f"grade-{card['id']}-{grade}"):
                    result = api_client.review_flashcard(API_BASE_URL, auth, card["id"], grade)
                    if result.status_code == 200:
                        next_date = result.json()["next_review_date"]
                        st.success(f"Recorded grade {grade} - next review {next_date}.")
                        st.rerun()
                    else:
                        show_api_error(result, "Recording that review")


def render_recommendations(auth: tuple[str, str]) -> None:
    st.header("Recommendations")
    try:
        response = api_client.get_recommendations(API_BASE_URL, auth)
    except api_client.ApiUnreachable:
        st.error(f"Could not reach the API at {API_BASE_URL}.")
        return

    if response.status_code != 200:
        show_api_error(response, "Loading recommendations")
        return

    recs = response.json()
    if not recs:
        st.info("No recommendations right now.")
        return

    # Recommendation shape depends on "type" (src/features/recommendations.py):
    #   overdue_review / weak_topic -> has "flashcard_id" + "front"
    #   uncovered_topic              -> has "doc_id", no flashcard fields
    # so render by type rather than assuming every item has the same keys.
    for rec in recs:
        label = rec["doc_id"] if rec["type"] == "uncovered_topic" else rec["front"]
        st.markdown(f"**{label}** ({rec['type']}) - {rec['reason']}")


def render_stats(auth: tuple[str, str]) -> None:
    st.header("Stats")
    try:
        response = api_client.get_stats(API_BASE_URL, auth)
    except api_client.ApiUnreachable:
        st.error(f"Could not reach the API at {API_BASE_URL}.")
        return

    if response.status_code != 200:
        show_api_error(response, "Loading stats")
        return

    calls = response.json()["llm_calls"]
    cols = st.columns(len(calls) or 1)
    for col, (provider, count) in zip(cols, calls.items()):
        col.metric(provider, count)


if not st.session_state.get("authed"):
    render_login()

credentials = st.session_state["credentials"]

with st.sidebar:
    healthy = get_health_status()
    # Literal unicode circles, not Slack/GitHub-style :shortcode: text - st.markdown()
    # runs plain Python-Markdown, which doesn't expand emoji shortcodes.
    status_dot = "\U0001f7e2" if healthy else "\U0001f534"
    st.markdown(f"{status_dot} **LightYear AI**")
    view = st.radio(
        "Navigate",
        ["Ask", "Quiz", "Flashcards", "Review", "Recommendations", "Stats"],
        label_visibility="collapsed",
    )
    st.divider()
    if st.button("Log out"):
        st.session_state.clear()
        st.rerun()

if view == "Ask":
    render_ask(credentials)
elif view == "Quiz":
    render_quiz(credentials)
elif view == "Flashcards":
    render_flashcards(credentials)
elif view == "Review":
    render_review(credentials)
elif view == "Recommendations":
    render_recommendations(credentials)
elif view == "Stats":
    render_stats(credentials)
