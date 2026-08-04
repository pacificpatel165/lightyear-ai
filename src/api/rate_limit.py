"""
In-memory fixed-window rate limiter (Track F, Concept 39).

Hand-rolled rather than a library (e.g. slowapi) on purpose - the point of
this concept is understanding the mechanism, and a fixed-window counter is
a small, easily-tested amount of code. Protects the API (and by extension
the LLM quota behind it) from being hammered by a single caller, the same
concern from the other side as the Groq rate limiting the RAGAS harness
ran into (Concept 37).

Deliberately simple for a single-user demo API: per-client (by IP),
in-memory only (resets on process restart, doesn't survive multiple
worker processes) - a real multi-instance deployment would need a shared
store (e.g. Redis), out of scope here per the same "skip production
hardening with no learning payoff" stance as Concept 34's no-auth decision.
"""

from __future__ import annotations

import logging
import time

logger = logging.getLogger(__name__)

MAX_REQUESTS_PER_WINDOW = 10
WINDOW_SECONDS = 60.0

# client_id -> (window_start_timestamp, count_in_window)
_windows: dict[str, tuple[float, int]] = {}


def is_allowed(client_id: str, now: float | None = None) -> bool:
    """
    Fixed-window limiter: returns True and records the request if `client_id`
    is under MAX_REQUESTS_PER_WINDOW requests in the current WINDOW_SECONDS
    window, False (and does not record) if the window's limit is already hit.
    A new window starts fresh the first request after the previous one expires.
    """
    now = now if now is not None else time.monotonic()
    window_start, count = _windows.get(client_id, (now, 0))

    if now - window_start >= WINDOW_SECONDS:
        window_start, count = now, 0

    if count >= MAX_REQUESTS_PER_WINDOW:
        logger.warning("Rate limit hit for %s: %d requests in current window", client_id, count)
        return False

    _windows[client_id] = (window_start, count + 1)
    return True


def reset() -> None:
    """Clears all tracked windows - mainly for tests."""
    _windows.clear()
