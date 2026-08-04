"""
Concept 30 — unit tests for the SM-2 scheduler.

Pure function, no I/O, no mocking needed - exhaustive numeric tests, same
style as test_chunker.py (Concept 12).
"""

from __future__ import annotations

import datetime

import pytest

from src.features.sm2 import next_review_date, sm2_update


def test_first_success_sets_interval_to_one_day():
    _, interval, reps = sm2_update(ease_factor=2.5, interval=0, repetitions=0, grade=4)
    assert interval == 1
    assert reps == 1


def test_second_success_sets_interval_to_six_days():
    _, interval, reps = sm2_update(ease_factor=2.5, interval=1, repetitions=1, grade=4)
    assert interval == 6
    assert reps == 2


def test_third_success_multiplies_interval_by_ease_factor():
    _, interval, reps = sm2_update(ease_factor=2.5, interval=6, repetitions=2, grade=4)
    assert interval == round(6 * 2.5)
    assert reps == 3


def test_failing_grade_resets_repetitions_and_interval():
    _, interval, reps = sm2_update(ease_factor=2.3, interval=16, repetitions=3, grade=1)
    assert interval == 1
    assert reps == 0


def test_perfect_recall_increases_ease_factor():
    new_ease, _, _ = sm2_update(ease_factor=2.5, interval=1, repetitions=1, grade=5)
    assert new_ease > 2.5


def test_poor_recall_decreases_ease_factor():
    new_ease, _, _ = sm2_update(ease_factor=2.5, interval=1, repetitions=1, grade=2)
    assert new_ease < 2.5


def test_ease_factor_never_drops_below_the_floor():
    ease = 1.3
    for _ in range(10):
        ease, _, _ = sm2_update(ease_factor=ease, interval=1, repetitions=0, grade=0)
    assert ease >= 1.3


def test_grade_out_of_range_raises():
    with pytest.raises(ValueError):
        sm2_update(ease_factor=2.5, interval=1, repetitions=1, grade=6)


def test_negative_grade_raises():
    with pytest.raises(ValueError):
        sm2_update(ease_factor=2.5, interval=1, repetitions=1, grade=-1)


def test_next_review_date_adds_interval_days():
    base = datetime.date(2026, 8, 4)
    assert next_review_date(6, from_date=base) == "2026-08-10"


def test_next_review_date_defaults_to_today():
    assert next_review_date(0) == datetime.date.today().isoformat()
