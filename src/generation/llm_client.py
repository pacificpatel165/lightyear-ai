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
researched), while Groq's llama-3.1-8b-instant offers 14,400 requests/day
free. See docs/decisions.md.
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv

from src.generation import gemini_client, groq_client
from src.utils.env import require_env

logger = logging.getLogger(__name__)

load_dotenv()


def _skip_llm_calls() -> bool:
    # Unset = false is the correct safe default for an opt-in debug flag
    # (unlike model/provider choice, absence here has one obvious meaning).
    return os.environ.get("SKIP_LLM_CALLS", "false").strip().lower() == "true"


def generate(prompt: str) -> str:
    if _skip_llm_calls():
        logger.warning(
            "SKIP_LLM_CALLS=true — not calling any LLM. Prompt was %d chars.", len(prompt)
        )
        return "[SKIP_LLM_CALLS=true] No LLM was called. No real answer generated."

    provider = require_env("GENERATION_PROVIDER").strip().lower()
    logger.info("Generation provider: %s", provider)

    if provider == "groq":
        return groq_client.generate(prompt)
    if provider == "gemini":
        return gemini_client.generate(prompt)
    raise ValueError(f"Unknown GENERATION_PROVIDER: {provider!r} (expected 'groq' or 'gemini')")
