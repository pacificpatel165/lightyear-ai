"""
Track S, Concept 7 — the full spike loop: retrieve, then generate.

Usage (run src.retrieval.spike_index first if you haven't):
    uv run python -m src.generation.spike_generate "How far is Proxima Centauri from Earth?"

If no question is given, a default example question is used. Requires
GEMINI_API_KEY in .env (see .env.example).
"""

import logging
import sys

from src.generation.gemini_client import generate
from src.generation.prompt import build_prompt
from src.retrieval.retriever import retrieve
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

DEFAULT_QUESTION = "How far is Proxima Centauri from Earth?"


def main() -> None:
    configure_logging()
    question = " ".join(sys.argv[1:]) or DEFAULT_QUESTION

    chunks = retrieve(question, top_k=3)
    prompt = build_prompt(question, chunks)
    answer = generate(prompt)

    print(f"\nQuestion: {question}\n")
    print(f"Answer:\n{answer}")


if __name__ == "__main__":
    main()
