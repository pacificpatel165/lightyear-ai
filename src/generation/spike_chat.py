"""
Track D, Concept 25 — a minimal interactive multi-turn loop.

Usage:
    uv run python -m src.generation.spike_chat

Type a question, get a grounded answer, then ask a follow-up -
src/generation/session.py folds prior turns into both the retrieval query
and the generation prompt. Type "exit" or "quit" to stop. In-memory only:
history resets every time you run this (see session.py's docstring for why).
"""

from __future__ import annotations

import logging

from src.generation.llm_client import generate
from src.generation.prompt import NO_CONTEXT_MESSAGE, build_prompt, validate_citations
from src.generation.session import add_turn, build_retrieval_query, format_history_for_prompt
from src.retrieval.retriever import retrieve_configured
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)


def main() -> None:
    configure_logging()
    history: list[dict] = []

    print("LightYear AI — multi-turn chat (type 'exit' to quit)\n")

    while True:
        question = input("You: ").strip()
        if question.lower() in ("exit", "quit"):
            break
        if not question:
            continue

        retrieval_query = build_retrieval_query(history, question)
        chunks = retrieve_configured(retrieval_query, top_k=3)

        if not chunks:
            logger.info("No chunks retrieved - skipping the LLM call (Concept 23).")
            answer = NO_CONTEXT_MESSAGE
        else:
            history_text = format_history_for_prompt(history)
            prompt = build_prompt(question, chunks, history_text=history_text)
            answer = generate(prompt)
            hallucinated = validate_citations(answer, chunks)
            if hallucinated:
                logger.warning("Answer cited unknown chunk id(s): %s", hallucinated)

        print(f"\nAssistant: {answer}\n")

        add_turn(history, "user", question)
        add_turn(history, "assistant", answer)


if __name__ == "__main__":
    main()
