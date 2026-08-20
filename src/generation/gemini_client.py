"""
Minimal Gemini client wrapper (Track S, Concept 7).

Crude on purpose: no retries, no rate-limit backoff, no streaming.

Model name and timeout come from .env (GEMINI_MODEL, REQUEST_TIMEOUT_SECONDS)
with no hardcoded fallback in code — .env is the single source of truth, so
there's no risk of a code constant silently drifting from what
.env.example documents. Missing config fails loudly (see src/utils/env.py)
instead of quietly falling back to a value that might already be stale —
Google can and does deprecate model names for new API keys
(gemini-2.5-flash-lite returned a 404 "no longer available to new users"
during development), and free-tier quota varies a lot by model:
gemini-2.5-flash's REAL limit was only 20 requests/day (confirmed via a
live 429 error, not the 250/day originally researched), while
gemini-3.5-flash-lite gets 500/day per the account dashboard. See
docs/decisions.md. Groq is still the default generation provider
(src/generation/llm_client.py) since openai/gpt-oss-20b's 1,000/day
(Concept 59) still beats Gemini's best free-tier model, just not by the
huge margin llama-3.1-8b-instant's 14,400/day used to; this module is
called directly only when GENERATION_PROVIDER=gemini is set for a
spot-check.

The SKIP_LLM_CALLS quota guard lives in llm_client.py now, not here — call
generate() via llm_client so both providers get it consistently.
"""

from __future__ import annotations

import logging

import google.generativeai as genai
from dotenv import load_dotenv

from src.utils.env import require_env, require_env_float

logger = logging.getLogger(__name__)

_configured = False


def _ensure_configured() -> None:
    global _configured
    if _configured:
        return
    load_dotenv()
    genai.configure(api_key=require_env("GEMINI_API_KEY"))
    _configured = True
    logger.info("Gemini client configured.")


def generate(prompt: str, model_name: str | None = None) -> str:
    _ensure_configured()
    model_name = model_name or require_env("GEMINI_MODEL")
    timeout = require_env_float("REQUEST_TIMEOUT_SECONDS")
    logger.info(
        "Calling Gemini model %r (prompt: %d chars, timeout=%.0fs)...",
        model_name,
        len(prompt),
        timeout,
    )

    model = genai.GenerativeModel(model_name)
    response = model.generate_content(prompt, request_options={"timeout": timeout})
    text = response.text

    logger.info("Gemini responded: %d chars", len(text))
    return text
