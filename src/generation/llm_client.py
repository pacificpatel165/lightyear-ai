"""
Provider-agnostic generation dispatcher.

Routes to whichever provider is configured via GENERATION_PROVIDER in .env
("groq" or "gemini") — no hardcoded default in code, .env is the single
source of truth (see src/utils/env.py). Centralizes the SKIP_LLM_CALLS
quota guard so both providers benefit identically — call generate() from
here, not gemini_client/groq_client directly.

Groq is the recommended provider (set in .env.example): Gemini's real
free-tier limit for gemini-2.5-flash turned out to be 20 requests/day
(found via a live 429 error, not the 250/day figure originally
researched), while Groq's openai/gpt-oss-20b (Concept 59, was
llama-3.1-8b-instant) offers 1,000 requests/day free - down from
llama-3.1-8b-instant's 14,400/day, but still ahead of Gemini's best free
tier (500/day) and a stronger model. See docs/decisions.md.

Also tracks a real-call counter per provider (Track F, Concept 39
guardrails) - in-memory only, resets on process restart, since this is
quota visibility ("how many calls today"), not a persisted audit log.
Counts only actual calls, not SKIP_LLM_CALLS short-circuits, since those
never touch a real quota.
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv

from src.generation import gemini_client, groq_client
from src.utils.env import require_env

logger = logging.getLogger(__name__)

load_dotenv()

_call_counts: dict[str, int] = {"groq": 0, "gemini": 0}


def _skip_llm_calls() -> bool:
    # Unset = false is the correct safe default for an opt-in debug flag
    # (unlike model/provider choice, absence here has one obvious meaning).
    return os.environ.get("SKIP_LLM_CALLS", "false").strip().lower() == "true"


def get_call_counts() -> dict[str, int]:
    """Returns a copy of the current per-provider real-call counts (since process start)."""
    return dict(_call_counts)


def reset_call_counts() -> None:
    """Zeroes the counters - mainly for tests."""
    for provider in _call_counts:
        _call_counts[provider] = 0


def generate(prompt: str) -> str:
    if _skip_llm_calls():
        logger.warning(
            "SKIP_LLM_CALLS=true — not calling any LLM. Prompt was %d chars.", len(prompt)
        )
        return "[SKIP_LLM_CALLS=true] No LLM was called. No real answer generated."

    provider = require_env("GENERATION_PROVIDER").strip().lower()
    logger.info("Generation provider: %s", provider)

    if provider == "groq":
        answer = groq_client.generate(prompt)
    elif provider == "gemini":
        answer = gemini_client.generate(prompt)
    else:
        raise ValueError(f"Unknown GENERATION_PROVIDER: {provider!r} (expected 'groq' or 'gemini')")

    _call_counts[provider] = _call_counts.get(provider, 0) + 1
    logger.info("Call count for %s: %d (this process)", provider, _call_counts[provider])
    return answer
