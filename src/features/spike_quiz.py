"""
Track E, Concept 28 — CLI demo for quiz generation.

Usage:
    uv run python -m src.features.spike_quiz "Mars"

If no topic is given, a default example topic is used. Uses whichever
provider GENERATION_PROVIDER selects in .env, same as spike_generate.py.
"""

from __future__ import annotations

import logging
import sys

from src.features.quiz import generate_quiz_question
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

DEFAULT_TOPIC = "Proxima Centauri"


def main() -> None:
    configure_logging()
    topic = " ".join(sys.argv[1:]) or DEFAULT_TOPIC

    quiz = generate_quiz_question(topic)

    print(f"\nQuiz question on {topic!r}:\n")
    print(quiz.question)
    for i, option in enumerate(quiz.options):
        marker = "*" if i == quiz.correct_index else " "
        print(f"  [{marker}] {i}. {option}")
    print(f"\nExplanation: {quiz.explanation}")
    print(f"Source: {quiz.source_chunk_id}")


if __name__ == "__main__":
    main()
