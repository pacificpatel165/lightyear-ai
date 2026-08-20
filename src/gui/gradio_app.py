"""
Track I, Concepts 62-63 — Gradio GUI for LightYear AI.

Same architecture choice as Streamlit (Track G, Concept 48): a real HTTP
client of the FastAPI app (src/api/main.py) via src/gui/api_client.py, not a
shortcut that calls src/features/src/generation functions in-process. Runs
alongside the Streamlit app (docs/decisions.md, Track I design checkpoint) -
this one is a single page covering every route (including /ask, which
Streamlit never got a tab for), designed to also work with Gradio's
`share=True` tunnel or a Hugging Face Spaces deploy, not just localhost.

Deliberate structural difference from streamlit_app.py: every callback here
is a plain function taking/returning ordinary Python values (str, list,
dict, tuple) with no Gradio component objects touched inside it. Streamlit's
whole-script-rerun model makes that split awkward there; Gradio's
one-callback-per-event model makes it natural here, so the actual view
logic (tests/test_gradio_app.py) is unit-testable the same way
api_client.py already is - only the thin `with gr.Blocks(...)` wiring at
the bottom of this file (component creation, .click() bindings, a handful
of gr.update()-returning wrapper functions for components that need
choices, not just a value, updated) touches Gradio directly, and that part
is manually verified against a running API instead, same "UI wiring isn't
unit-tested" convention as streamlit_app.py - but unlike streamlit_app.py,
this file is NOT in pyproject.toml's coverage omit list, since most of it
(the callback logic) is genuinely covered.

Run locally with:
    uv run python -m src.gui.gradio_app

Requires .env to have API_BASE_URL set (see .env.example) - defaults to the
local API, can be pointed at the live Render deploy instead. Set
GRADIO_SHARE=true in .env to open a temporary public share=True tunnel
instead of localhost-only (Concept 65) - optional, defaults to false.
"""

from __future__ import annotations

import logging
import os

import gradio as gr
from dotenv import load_dotenv
from src.gui import api_client
from src.utils.env import require_env
from src.utils.logging_config import configure_logging

load_dotenv()
configure_logging()
logger = logging.getLogger(__name__)


def _base_url() -> str:
    """Read lazily, not at import time - test_gradio_app.py imports this
    module directly (unlike streamlit_app.py, which no test imports), and
    CI has no .env at all (see .github/workflows/pytest.yml). A module-level
    `require_env()` call would fail test collection there; each callback
    reads it only when actually invoked, same as every other config read in
    this project via src/utils/env.py."""
    return require_env("API_BASE_URL")


# Space-themed background (a layered starfield via CSS gradients, no image
# asset to bundle/host) + card styling. Plain CSS only, kept as one string
# so the whole GUI stays a single self-contained file like streamlit_app.py
# was. Concept 65 follow-up (real-use feedback): the login form and the
# logged-in shell both need an explicit max-width and centering - Gradio's
# default is full-bleed, which read as unpolished on a wide screen.
CUSTOM_CSS = """
.gradio-container {
    background:
        radial-gradient(1px 1px at 10% 15%, #ffffff 100%, transparent 0),
        radial-gradient(1px 1px at 25% 45%, #cdd6f4 100%, transparent 0),
        radial-gradient(1.5px 1.5px at 40% 10%, #ffffff 100%, transparent 0),
        radial-gradient(1px 1px at 60% 70%, #cdd6f4 100%, transparent 0),
        radial-gradient(1.5px 1.5px at 75% 30%, #ffffff 100%, transparent 0),
        radial-gradient(1px 1px at 85% 85%, #cdd6f4 100%, transparent 0),
        radial-gradient(1px 1px at 92% 50%, #ffffff 100%, transparent 0),
        radial-gradient(1.5px 1.5px at 15% 90%, #ffffff 100%, transparent 0),
        radial-gradient(circle at 15% 20%, #1b2a4a 0%, #0a0e1a 55%, #050710 100%)
        !important;
    color: #e8ecf5 !important;
}

/* Login screen: a narrow, centered card instead of full page width. */
#login_group {
    max-width: 440px !important;
    margin: 8vh auto !important;
    padding: 32px !important;
}

/* Logged-in shell: centered, readable max-width like a real app, not a
   full-bleed page - matches the login card's professional-dashboard look. */
#app_group {
    max-width: 1000px !important;
    margin: 24px auto !important;
    padding: 0 16px !important;
}

#login_group, #app_group .tabitem, .gr-group {
    background: rgba(255, 255, 255, 0.05) !important;
    border-radius: 14px !important;
    border: 1px solid rgba(255, 255, 255, 0.09) !important;
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.35) !important;
}

.gradio-container h1, .gradio-container h2, .gradio-container h3 {
    color: #f4f6fb !important;
}

#app_group .tabs {
    margin-top: 8px !important;
}

.gradio-container button.primary {
    background: linear-gradient(135deg, #6b8afd 0%, #8f6bfd 100%) !important;
    border: none !important;
}
"""

# api_client.TOPIC_HINT is the single source of truth (see its own comment
# there) - both GUIs render the identical wording, just in each one's own
# markup: Gradio wraps it in Markdown italics, Streamlit renders it plain
# via st.caption().
TOPIC_HINT_MD = f"*{api_client.TOPIC_HINT}*"


# ---------------------------------------------------------------------------
# Callback logic - plain Python in, plain Python out. No `gr.*` component
# objects are read or written here; see tests/test_gradio_app.py.
# ---------------------------------------------------------------------------


def _error_message(response, action: str) -> str:
    """Mirrors streamlit_app.py's show_api_error(), returned as a string
    instead of rendered directly, so both GUIs give the same explanation for
    the same status codes (429's fixed-window rate limiter, 401, etc.)."""
    if response.status_code == 429:
        return (
            f"{action} was blocked - too many requests in the last minute. "
            "This API allows a limited number of calls per minute across "
            "every route, to protect real LLM quota from being burned "
            "through by accident. Wait under a minute, then try again."
        )
    if response.status_code == 401:
        return "Your session's credentials were rejected. Log out and log back in."

    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = None

    message = f"{action} failed ({response.status_code})."
    if detail:
        message += f" {detail}"
    return message


def do_login(username: str, password: str) -> tuple[tuple[str, str] | None, str]:
    """Returns (auth_tuple_or_None, message). Same verification mechanism as
    Streamlit's login: no dedicated login endpoint exists, so a real
    protected route (GET /stats) is called and 200-vs-401 is the answer."""
    if not username or not password:
        return None, "Enter a username and password."

    base_url = _base_url()
    try:
        response = api_client.get_stats(base_url, auth=(username, password))
    except api_client.ApiUnreachable:
        return None, f"Could not reach the API at {base_url}. Is it running?"

    if response.status_code == 200:
        return (username, password), "Logged in."
    return None, "Invalid username or password."


def do_ask(
    auth: tuple[str, str] | None, question: str, chat_history: list[list[str]]
) -> tuple[list[list[str]], str]:
    """chat_history is Gradio Chatbot's [[user, bot], ...] format (type=
    'tuples'). Returns (updated_history, new_question_textbox_value) - the
    textbox is cleared on a successful round-trip."""
    if not auth:
        return chat_history, question
    if not question or not question.strip():
        return chat_history, question

    api_history = []
    for user_msg, bot_msg in chat_history:
        api_history.append({"role": "user", "content": user_msg})
        if bot_msg:
            api_history.append({"role": "assistant", "content": bot_msg})

    base_url = _base_url()
    try:
        response = api_client.ask_question(base_url, auth, question, api_history)
    except api_client.ApiUnreachable:
        return chat_history + [[question, f"Could not reach the API at {base_url}."]], ""

    if response.status_code != 200:
        return chat_history + [[question, _error_message(response, "Asking")]], ""

    answer = response.json()["answer"]
    return chat_history + [[question, answer]], ""


def do_generate_quiz(auth: tuple[str, str] | None, topic: str):
    """Returns (question_markdown, options_list, quiz_state_dict_or_None, status_message)."""
    if not auth:
        return "", [], None, "Log in first."
    if not topic or not topic.strip():
        return "", [], None, "Enter a topic."

    base_url = _base_url()
    try:
        response = api_client.generate_quiz(base_url, auth, topic)
    except api_client.ApiUnreachable:
        return "", [], None, f"Could not reach the API at {base_url}."

    if response.status_code == 404:
        return "", [], None, f"No content found for '{topic}' - try a different topic."
    if response.status_code != 200:
        return "", [], None, _error_message(response, "Generating a quiz")

    quiz = response.json()
    return quiz["question"], quiz["options"], quiz, ""


def do_submit_quiz_answer(quiz_state: dict | None, selected: str | None) -> str:
    if not quiz_state:
        return "Generate a quiz question first."
    if selected is None:
        return "Choose an answer first."

    correct = quiz_state["options"][quiz_state["correct_index"]]
    if selected == correct:
        result = f"**Correct.** {quiz_state['explanation']}"
    else:
        result = f"**Not quite** - the correct answer is: {correct}. {quiz_state['explanation']}"
    return f"{result}\n\nSource: `{quiz_state['source_chunk_id']}`"


def do_create_flashcard(auth: tuple[str, str] | None, topic: str) -> str:
    if not auth:
        return "Log in first."
    if not topic or not topic.strip():
        return "Enter a topic."

    base_url = _base_url()
    try:
        response = api_client.generate_flashcard(base_url, auth, topic)
    except api_client.ApiUnreachable:
        return f"Could not reach the API at {base_url}."

    if response.status_code == 404:
        return f"No content found for '{topic}' - try a different topic."
    if response.status_code != 200:
        return _error_message(response, "Generating a flashcard")

    card = response.json()
    return (
        f"**Front:** {card['front']}\n\n**Back:** {card['back']}\n\n"
        f"Saved as flashcard #{card['id']} - source: `{card['source_chunk_id']}`"
    )


def _due_card_label(card: dict) -> str:
    """id-prefixed so it's a stable, unique Dropdown value even if two due
    cards happen to share the same front text."""
    return f"#{card['id']} - {card['front']}"


def do_load_due_flashcards(auth: tuple[str, str] | None):
    """Returns (dropdown_choices, due_cards_state, status_message)."""
    if not auth:
        return [], [], "Log in first."

    base_url = _base_url()
    try:
        response = api_client.get_due_flashcards(base_url, auth)
    except api_client.ApiUnreachable:
        return [], [], f"Could not reach the API at {base_url}."

    if response.status_code != 200:
        return [], [], _error_message(response, "Loading due flashcards")

    due = response.json()
    if not due:
        return [], [], "No flashcards due for review right now."
    return [_due_card_label(card) for card in due], due, ""


def do_reveal_flashcard(selected_label: str | None, due_cards: list[dict]) -> str:
    if not selected_label or not due_cards:
        return ""
    for card in due_cards:
        if _due_card_label(card) == selected_label:
            return f"**Back:** {card['back']}"
    return ""


def do_grade_flashcard(
    auth: tuple[str, str] | None,
    selected_label: str | None,
    due_cards: list[dict],
    grade: str | None,
) -> str:
    if not auth:
        return "Log in first."
    if not selected_label or not due_cards:
        return "Load and pick a due flashcard first."
    if grade is None:
        return "Choose a grade (0-5) first."

    card_id = next(
        (card["id"] for card in due_cards if _due_card_label(card) == selected_label), None
    )
    if card_id is None:
        return "Could not find that flashcard - reload the due list."

    base_url = _base_url()
    try:
        response = api_client.review_flashcard(base_url, auth, card_id, int(grade))
    except api_client.ApiUnreachable:
        return f"Could not reach the API at {base_url}."

    if response.status_code != 200:
        return _error_message(response, "Recording that review")

    next_date = response.json()["next_review_date"]
    return f"Recorded grade {grade} - next review {next_date}."


def do_recommendations(auth: tuple[str, str] | None) -> str:
    if not auth:
        return "Log in first."

    base_url = _base_url()
    try:
        response = api_client.get_recommendations(base_url, auth)
    except api_client.ApiUnreachable:
        return f"Could not reach the API at {base_url}."

    if response.status_code != 200:
        return _error_message(response, "Loading recommendations")

    recs = response.json()
    if not recs:
        return "No recommendations right now."

    # Shape depends on "type" (src/features/recommendations.py):
    #   overdue_review / weak_topic -> has "flashcard_id" + "front"
    #   uncovered_topic              -> has "doc_id", no flashcard fields
    lines = []
    for rec in recs:
        label = rec["doc_id"] if rec["type"] == "uncovered_topic" else rec["front"]
        lines.append(f"- **{label}** ({rec['type']}) - {rec['reason']}")
    return "\n".join(lines)


def do_stats(auth: tuple[str, str] | None) -> str:
    if not auth:
        return "Log in first."

    base_url = _base_url()
    try:
        response = api_client.get_stats(base_url, auth)
    except api_client.ApiUnreachable:
        return f"Could not reach the API at {base_url}."

    if response.status_code != 200:
        return _error_message(response, "Loading stats")

    calls = response.json()["llm_calls"]
    if not calls:
        return "No LLM calls recorded yet this process."
    return "\n".join(f"- **{provider}**: {count}" for provider, count in calls.items())


# ---------------------------------------------------------------------------
# Blocks wiring - the only part of this file that touches gr.* objects
# directly (component creation, .click() bindings, gr.update() calls).
# Not covered by tests/test_gradio_app.py - unlike streamlit_app.py this
# file isn't added to pyproject.toml's coverage omit list, since most of
# the file (the callback logic above) genuinely is tested; this section is
# manually verified against a running API instead, the same way the
# untestable parts of any file are, without hiding the rest of the file's
# real coverage number behind a blanket omit.
# ---------------------------------------------------------------------------


def _handle_login(username, password):
    auth, message = do_login(username, password)
    if auth:
        return auth, "", gr.update(visible=False), gr.update(visible=True)
    return None, message, gr.update(visible=True), gr.update(visible=False)


def _handle_logout():
    return None, gr.update(visible=True), gr.update(visible=False), "", ""


def _handle_generate_quiz(auth, topic):
    """Radio/Dropdown components need gr.update(choices=...) to change their
    choice set - a plain list return is read as the new *value*, not new
    choices, which would error against a single-select Radio. do_generate_quiz
    itself stays gr.-free and tested; only this wiring-layer wrapper touches
    gr.update()."""
    question_md, options, quiz_state_value, status = do_generate_quiz(auth, topic)
    return question_md, gr.update(choices=options, value=None), quiz_state_value, status


def _handle_load_due_flashcards(auth):
    labels, due_cards, status = do_load_due_flashcards(auth)
    return gr.update(choices=labels, value=None), due_cards, status


def build_app() -> gr.Blocks:
    with gr.Blocks(css=CUSTOM_CSS, title="LightYear AI") as demo:
        auth_state = gr.State(value=None)
        quiz_state = gr.State(value=None)
        due_cards_state = gr.State(value=[])

        with gr.Group(visible=True, elem_id="login_group") as login_group:
            gr.Markdown("# \U0001f52d LightYear AI")
            gr.Markdown("Sign in with your admin credentials to continue.")
            username_box = gr.Textbox(label="Username")
            password_box = gr.Textbox(label="Password", type="password")
            login_button = gr.Button("Log in", variant="primary")
            login_message = gr.Markdown("")

        with gr.Group(visible=False, elem_id="app_group") as app_group:
            with gr.Row():
                gr.Markdown("# \U0001f52d LightYear AI")
                logout_button = gr.Button("Log out", size="sm")

            with gr.Tabs():
                with gr.Tab("Ask"):
                    gr.Markdown(TOPIC_HINT_MD)
                    chatbot = gr.Chatbot(label="Ask LightYear AI", type="tuples")
                    question_box = gr.Textbox(
                        label="Question",
                        placeholder="e.g. How far is Proxima Centauri from Earth?",
                    )
                    ask_button = gr.Button("Ask", variant="primary")

                with gr.Tab("Quiz"):
                    gr.Markdown(TOPIC_HINT_MD)
                    quiz_topic = gr.Textbox(label="Topic", placeholder="e.g. Mars, black holes")
                    quiz_button = gr.Button("Generate quiz", variant="primary")
                    quiz_question_md = gr.Markdown("")
                    quiz_options = gr.Radio(choices=[], label="Choose an answer")
                    quiz_submit_button = gr.Button("Submit answer")
                    quiz_result_md = gr.Markdown("")
                    quiz_status_md = gr.Markdown("")

                with gr.Tab("Flashcards"):
                    gr.Markdown(TOPIC_HINT_MD)
                    gr.Markdown("### Create a flashcard")
                    fc_topic = gr.Textbox(label="Topic", placeholder="e.g. Mars, black holes")
                    fc_create_button = gr.Button("Generate flashcard", variant="primary")
                    fc_card_md = gr.Markdown("")

                    gr.Markdown("### Review due flashcards")
                    fc_refresh_button = gr.Button("Load due flashcards")
                    fc_due_dropdown = gr.Dropdown(choices=[], label="Due flashcard")
                    fc_reveal_button = gr.Button("Show answer")
                    fc_back_md = gr.Markdown("")
                    fc_grade_dropdown = gr.Dropdown(
                        choices=["0", "1", "2", "3", "4", "5"],
                        label="Grade (0 = no idea, 5 = perfect recall)",
                    )
                    fc_grade_button = gr.Button("Submit grade")
                    fc_status_md = gr.Markdown("")

                with gr.Tab("Recommendations"):
                    rec_refresh_button = gr.Button("Refresh", variant="primary")
                    rec_md = gr.Markdown("")

                with gr.Tab("Stats"):
                    stats_refresh_button = gr.Button("Refresh", variant="primary")
                    stats_md = gr.Markdown("")

        login_button.click(
            _handle_login,
            inputs=[username_box, password_box],
            outputs=[auth_state, login_message, login_group, app_group],
        )
        # Real-use feedback: pressing Enter in either field did nothing -
        # gr.Textbox only fires .submit() on Enter for the component that
        # has focus, so both fields need their own binding to the same
        # handler, not just the button's .click().
        username_box.submit(
            _handle_login,
            inputs=[username_box, password_box],
            outputs=[auth_state, login_message, login_group, app_group],
        )
        password_box.submit(
            _handle_login,
            inputs=[username_box, password_box],
            outputs=[auth_state, login_message, login_group, app_group],
        )
        logout_button.click(
            _handle_logout,
            outputs=[auth_state, login_group, app_group, username_box, password_box],
        )

        ask_button.click(
            do_ask, inputs=[auth_state, question_box, chatbot], outputs=[chatbot, question_box]
        )
        question_box.submit(
            do_ask, inputs=[auth_state, question_box, chatbot], outputs=[chatbot, question_box]
        )

        quiz_button.click(
            _handle_generate_quiz,
            inputs=[auth_state, quiz_topic],
            outputs=[quiz_question_md, quiz_options, quiz_state, quiz_status_md],
        )
        quiz_submit_button.click(
            do_submit_quiz_answer, inputs=[quiz_state, quiz_options], outputs=[quiz_result_md]
        )

        fc_create_button.click(
            do_create_flashcard, inputs=[auth_state, fc_topic], outputs=[fc_card_md]
        )
        fc_refresh_button.click(
            _handle_load_due_flashcards,
            inputs=[auth_state],
            outputs=[fc_due_dropdown, due_cards_state, fc_status_md],
        )
        fc_reveal_button.click(
            do_reveal_flashcard, inputs=[fc_due_dropdown, due_cards_state], outputs=[fc_back_md]
        )
        fc_grade_button.click(
            do_grade_flashcard,
            inputs=[auth_state, fc_due_dropdown, due_cards_state, fc_grade_dropdown],
            outputs=[fc_status_md],
        )

        rec_refresh_button.click(do_recommendations, inputs=[auth_state], outputs=[rec_md])
        stats_refresh_button.click(do_stats, inputs=[auth_state], outputs=[stats_md])

    return demo


def _share_enabled() -> bool:
    """Track I, Concept 65 - GRADIO_SHARE is optional, unlike API_BASE_URL,
    so it's read via plain os.environ.get() (default false) rather than
    require_env(): a plain `uv run python -m src.gui.gradio_app` should
    never accidentally open a public tunnel just because .env is missing
    this one line. Same boolean-parsing convention as dev.py's _flag().
    Public sharing is otherwise safe by design (docs/decisions.md) - the
    admin credential gate still applies over the tunnel, since credentials
    are verified against the real API on every login, not bypassed for a
    public URL."""
    return os.environ.get("GRADIO_SHARE", "").strip().lower() in ("1", "true", "yes", "on")


def _server_name() -> str:
    """Docker-compose follow-up: defaults to Gradio's own default
    (127.0.0.1, localhost-only) so nothing changes for a plain local run.
    The Docker Compose `gradio` service sets GRADIO_SERVER_NAME=0.0.0.0
    (docker-compose.yml) so the port mapping to the host actually works -
    a process bound to 127.0.0.1 inside a container is unreachable from
    outside it, container or host, regardless of `ports:` mappings."""
    return os.environ.get("GRADIO_SERVER_NAME", "127.0.0.1").strip() or "127.0.0.1"


if __name__ == "__main__":
    build_app().launch(share=_share_enabled(), server_name=_server_name())
