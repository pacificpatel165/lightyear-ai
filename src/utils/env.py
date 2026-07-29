"""
Env-var helpers.

Config values that matter (model names, provider choice, timeouts) live
only in .env — code never hardcodes a fallback for them, so there's exactly
one source of truth (avoids the drift risk of a code constant and
.env.example silently disagreeing). Missing config fails loudly and says
what to fix, same pattern already used for API keys.
"""

from __future__ import annotations

import os


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f"{name} not set in .env. Copy .env.example to .env and fill it in, "
            f"or check .env still has {name} after an edit."
        )
    return value


def require_env_float(name: str) -> float:
    raw = require_env(name)
    try:
        return float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name}={raw!r} in .env is not a valid number.") from exc
