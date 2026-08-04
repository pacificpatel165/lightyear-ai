"""
Track E, Concept 30 — CLI demo: review due flashcards.

Usage:
    uv run python -m src.features.spike_flashcard_review

Shows each due flashcard's front, waits for you to think of the answer,
reveals the back, then asks you to grade your own recall 0-5 (SM-2's
scale) to schedule the next review.
"""

from __future__ import annotations

import logging

from src.features.flashcard_store import get_due_flashcards, review_flashcard
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)


def main() -> None:
    configure_logging()
    due = get_due_flashcards()

    if not due:
        print("No flashcards due for review.")
        return

    print(f"{len(due)} flashcard(s) due for review.\n")

    for card in due:
        print(f"Front: {card['front']}")
        input("(press Enter to reveal the answer) ")
        print(f"Back:  {card['back']}\n")

        while True:
            raw_grade = input("Grade your recall 0-5 (0=blackout, 5=perfect): ").strip()
            if raw_grade.isdigit() and 0 <= int(raw_grade) <= 5:
                grade = int(raw_grade)
                break
            print("Enter a number from 0 to 5.")

        result = review_flashcard(card["id"], grade)
        print(f"Next review: {result['next_review_date']}\n")


if __name__ == "__main__":
    main()
