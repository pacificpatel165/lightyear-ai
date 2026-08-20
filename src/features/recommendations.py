"""
Recommendation logic (Track E, Concept 32).

Rule-based, not ML - three explainable rules over data this project
already tracks (flashcard SM-2 state + document coverage), deliberately
NOT quiz history (never captured anywhere in the current flow). See the
Concept 31 design checkpoint in docs/learning-log.md for the full
rationale.

build_recommendations() is pure (plain data in, plain data out, zero I/O) -
get_recommendations() is the thin wrapper that actually reads
flashcard_store / data/processed. Same split as sm2.py (Concept 29/30).
"""

from __future__ import annotations

import datetime
import logging

from src.features import flashcard_store
from src.ingestion.loader import load_documents

logger = logging.getLogger(__name__)

_WEAK_EASE_THRESHOLD = 2.0


def _doc_id_from_chunk_id(chunk_id: str) -> str:
    """Recovers the source doc_id from a chunk_id shaped '{doc_id}-{index}' (see chunker.py)."""
    return chunk_id.rsplit("-", 1)[0]


def build_recommendations(
    flashcards: list[dict], all_doc_ids: list[str], today: str | None = None
) -> list[dict]:
    """
    Pure function: given every flashcard's current state and every known
    document id, returns a prioritized list of recommendations - overdue
    reviews first (most overdue first), then weak/low-ease topics not
    already covered by an overdue recommendation (lowest ease first), then
    topics with no flashcards created at all. Each item has a "type" and a
    human-readable "reason", so every recommendation is explainable.
    """
    today = today or datetime.date.today().isoformat()

    overdue = sorted(
        (f for f in flashcards if f["next_review_date"] < today),
        key=lambda f: f["next_review_date"],
    )
    overdue_ids = {f["id"] for f in overdue}

    weak = sorted(
        (
            f
            for f in flashcards
            if f["id"] not in overdue_ids and f["ease_factor"] < _WEAK_EASE_THRESHOLD
        ),
        key=lambda f: f["ease_factor"],
    )

    covered_doc_ids = {_doc_id_from_chunk_id(f["source_chunk_id"]) for f in flashcards}
    uncovered_doc_ids = [
        doc_id for doc_id in all_doc_ids if doc_id not in covered_doc_ids
    ]

    recommendations: list[dict] = []

    for f in overdue:
        days_overdue = (
            datetime.date.fromisoformat(today)
            - datetime.date.fromisoformat(f["next_review_date"])
        ).days
        recommendations.append(
            {
                "type": "overdue_review",
                "flashcard_id": f["id"],
                "front": f["front"],
                "reason": f"{days_overdue} day(s) overdue for review",
            }
        )

    for f in weak:
        recommendations.append(
            {
                "type": "weak_topic",
                "flashcard_id": f["id"],
                "front": f["front"],
                "reason": (
                    f"low ease factor ({f['ease_factor']:.2f}) - "
                    "you've been struggling with this"
                ),
            }
        )

    for doc_id in uncovered_doc_ids:
        recommendations.append(
            {
                "type": "uncovered_topic",
                "doc_id": doc_id,
                "reason": "no flashcards created for this topic yet",
            }
        )

    logger.info(
        "Built %d recommendation(s): %d overdue, %d weak, %d uncovered",
        len(recommendations),
        len(overdue),
        len(weak),
        len(uncovered_doc_ids),
    )
    return recommendations


def get_recommendations() -> list[dict]:
    """I/O wrapper: reads real flashcard state and the real corpus, then
    calls build_recommendations()."""
    flashcards = flashcard_store.get_all_flashcards()
    docs = load_documents()
    all_doc_ids = [d["id"] for d in docs]
    return build_recommendations(flashcards, all_doc_ids)
