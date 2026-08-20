"""
SM-2 spaced-repetition scheduler (Track E, Concept 30).

Pure algorithm, zero I/O - see the Concept 29 design checkpoint in
docs/learning-log.md for the exact formula and why it's kept separate from
the SQLite persistence layer (flashcard_store.py). Constants (1 day,
6 days, the ease-adjustment coefficients, the 1.3 floor) are Wozniak's
original published SM-2 values, not tuned by this project.
"""

from __future__ import annotations

import datetime
import logging

logger = logging.getLogger(__name__)

_MIN_EASE_FACTOR = 1.3
_PASSING_GRADE = 3


def sm2_update(
    ease_factor: float, interval: int, repetitions: int, grade: int
) -> tuple[float, int, int]:
    """
    Given a flashcard's current SM-2 state and a 0-5 recall grade, returns
    the (new_ease_factor, new_interval, new_repetitions) after this review.

    grade < 3 is a fail: repetitions and interval reset, restarting the
    schedule. grade >= 3 is a pass: interval grows - fixed at 1 day for the
    first success, 6 days for the second, then interval * ease_factor from
    the third success onward.
    """
    if not (0 <= grade <= 5):
        raise ValueError(f"grade must be 0-5, got {grade}")

    if grade < _PASSING_GRADE:
        new_repetitions = 0
        new_interval = 1
    else:
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = round(interval * ease_factor)
        new_repetitions = repetitions + 1

    new_ease_factor = ease_factor + (0.1 - (5 - grade) * (0.08 + (5 - grade) * 0.02))
    new_ease_factor = max(new_ease_factor, _MIN_EASE_FACTOR)

    logger.info(
        "SM-2 update: grade=%d ease %.2f->%.2f interval %d->%d reps %d->%d",
        grade,
        ease_factor,
        new_ease_factor,
        interval,
        new_interval,
        repetitions,
        new_repetitions,
    )
    return new_ease_factor, new_interval, new_repetitions


def next_review_date(interval: int, from_date: datetime.date | None = None) -> str:
    """Returns the ISO date string `interval` days after `from_date` (defaults to today)."""
    base = from_date or datetime.date.today()
    return (base + datetime.timedelta(days=interval)).isoformat()
