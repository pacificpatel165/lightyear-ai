"""
Concept 39 — unit tests for the in-memory fixed-window rate limiter.

Pure logic + a module-level dict, no real I/O or timing dependency - `now`
is passed explicitly to is_allowed() so tests are deterministic and instant,
same reasoning as sm2.py's `from_date` parameter (Concept 30).
"""

from __future__ import annotations

import pytest

from src.api import rate_limit


@pytest.fixture(autouse=True)
def _reset():
    rate_limit.reset()
    yield
    rate_limit.reset()


def test_requests_under_the_limit_are_allowed():
    for _ in range(rate_limit.MAX_REQUESTS_PER_WINDOW):
        assert rate_limit.is_allowed("client-a", now=0.0) is True


def test_request_over_the_limit_is_rejected():
    for _ in range(rate_limit.MAX_REQUESTS_PER_WINDOW):
        rate_limit.is_allowed("client-a", now=0.0)

    assert rate_limit.is_allowed("client-a", now=0.0) is False


def test_different_clients_have_independent_windows():
    for _ in range(rate_limit.MAX_REQUESTS_PER_WINDOW):
        rate_limit.is_allowed("client-a", now=0.0)

    assert rate_limit.is_allowed("client-a", now=0.0) is False
    assert rate_limit.is_allowed("client-b", now=0.0) is True


def test_a_new_window_resets_the_count():
    for _ in range(rate_limit.MAX_REQUESTS_PER_WINDOW):
        rate_limit.is_allowed("client-a", now=0.0)
    assert rate_limit.is_allowed("client-a", now=0.0) is False

    later = rate_limit.WINDOW_SECONDS + 1
    assert rate_limit.is_allowed("client-a", now=later) is True


def test_request_right_at_the_window_boundary_starts_a_new_window():
    rate_limit.is_allowed("client-a", now=0.0)
    at_boundary = rate_limit.WINDOW_SECONDS

    assert rate_limit.is_allowed("client-a", now=at_boundary) is True


def test_reset_clears_all_clients():
    rate_limit.is_allowed("client-a", now=0.0)
    rate_limit.reset()

    for _ in range(rate_limit.MAX_REQUESTS_PER_WINDOW):
        assert rate_limit.is_allowed("client-a", now=0.0) is True
