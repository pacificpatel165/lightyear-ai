"""
Track E, Concept 30 — CLI demo: generate a flashcard and store it.

Usage:
    uv run python -m src.features.spike_flashcard_create "Mars"
"""

from __future__ import annotations

import logging
import sys

from src.features.flashcard import generate_flashcard
from src.features.flashcard_store import add_flashcard
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

DEFAULT_TOPIC = "Proxima Centauri"


def main() -> None:
    configure_logging()
    topic = " ".join(sys.argv[1:]) or DEFAULT_TOPIC

    card = generate_flashcard(topic)
    card_id = add_flashcard(card.front, card.back, card.source_chunk_id)

    print(f"\nCreated flashcard id={card_id} on {topic!r}:")
    print(f"  Front: {card.front}")
    print(f"  Back:  {card.back}")
    print(f"  Source: {card.source_chunk_id}")


if __name__ == "__main__":
    main()
