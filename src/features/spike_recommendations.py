"""
Track E, Concept 32 — CLI demo: what to study next.

Usage:
    uv run python -m src.features.spike_recommendations

No LLM call - pure rule-based logic over real flashcard state and the real
corpus (data/processed).
"""

from __future__ import annotations

import logging

from src.features.recommendations import get_recommendations
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

_LABELS = {
    "overdue_review": "OVERDUE",
    "weak_topic": "WEAK TOPIC",
    "uncovered_topic": "UNCOVERED TOPIC",
}


def main() -> None:
    configure_logging()
    recs = get_recommendations()

    if not recs:
        print(
            "Nothing to recommend - either no flashcards exist yet, or everything is in good shape."
        )
        return

    print(f"{len(recs)} recommendation(s):\n")
    for rec in recs:
        label = _LABELS.get(rec["type"], rec["type"])
        target = rec.get("front") or rec.get("doc_id")
        print(f"[{label}] {target}")
        print(f"  reason: {rec['reason']}\n")


if __name__ == "__main__":
    main()
