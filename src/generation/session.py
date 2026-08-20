"""
Conversation / session memory (Track D, Concept 25).

In-memory only - a plain list of turns held by the caller (e.g. spike_chat.py's
loop, or a future API request's session), not persisted to disk or a
database. Deliberate scope decision for a $0/CPU-only learning project:
real persistence (a session store, per-user history) is a Track F/API
concern, not a generation-layer one.

A follow-up question needs help in two different places, addressed
separately here:
  - Retrieval: a bare follow-up like "What about the Moon?" embeds poorly
    on its own - Concept 13 covered why sentence embeddings need enough
    context to disambiguate meaning. build_retrieval_query() folds in the
    most recent user question(s) so retrieval has something real to match
    against.
  - Generation: the model needs to see what was already said, to stay
    coherent across turns. format_history_for_prompt() formats recent
    turns for prompt.py's build_prompt(history_text=...) argument.

Uses a cheap string-concatenation heuristic rather than an LLM-based
query-rewrite step (the "proper" production approach) - see
docs/decisions.md for the tradeoff.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# How many prior USER turns get folded into the retrieval query.
MAX_HISTORY_TURNS_FOR_RETRIEVAL = 1
# How many prior turns (user + assistant) the LLM actually sees in the prompt.
MAX_HISTORY_TURNS_FOR_PROMPT = 3


def add_turn(history: list[dict], role: str, content: str) -> None:
    """Appends one turn ({"role": "user"|"assistant", "content": ...}) to `history`, in place."""
    if role not in ("user", "assistant"):
        raise ValueError(f"role must be 'user' or 'assistant', got {role!r}")
    history.append({"role": role, "content": content})
    logger.info(
        "Added %s turn (%d chars); history now has %d turn(s)", role, len(content), len(history)
    )


def build_retrieval_query(history: list[dict], question: str) -> str:
    """
    Folds the most recent user question(s) into `question` before
    embedding, so a context-dependent follow-up has enough content to
    retrieve against, rather than being embedded as a near-meaningless
    fragment on its own.
    """
    user_turns = [turn["content"] for turn in history if turn["role"] == "user"]
    recent = user_turns[-MAX_HISTORY_TURNS_FOR_RETRIEVAL:]

    if not recent:
        return question

    query = " ".join(recent + [question])
    logger.info("Retrieval query expanded with %d prior user turn(s): %r", len(recent), query)
    return query


def format_history_for_prompt(history: list[dict]) -> str:
    """Formats the most recent turns as plain conversation text for
    build_prompt()'s history_text argument."""
    recent = history[-MAX_HISTORY_TURNS_FOR_PROMPT:]
    if not recent:
        return ""
    return "\n".join(f"{turn['role'].capitalize()}: {turn['content']}" for turn in recent)
