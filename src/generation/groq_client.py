"""
Minimal Groq client wrapper — the default generation provider.

Model name and timeout come from .env (GROQ_MODEL, REQUEST_TIMEOUT_SECONDS)
with no hardcoded fallback in code — .env is the single source of truth
(see src/utils/env.py). Free-tier headroom is still higher than Gemini's
real limit (20 requests/day for gemini-2.5-flash, confirmed via a live 429
error — see docs/decisions.md): openai/gpt-oss-20b (Concept 59) offers
1,000 requests/day free - a real drop from the prior model
(llama-3.1-8b-instant, 14,400/day), verified against Groq's own
rate-limits docs before switching, but still comfortably ahead of Gemini's
best free tier (500/day). This is why Groq stays the default dev-loop
provider in src/generation/llm_client.py, with Gemini kept only for
occasional spot-checks.
"""

from __future__ import annotations

import logging

from dotenv import load_dotenv
from groq import Groq

from src.utils.env import require_env, require_env_float

logger = logging.getLogger(__name__)

_client: Groq | None = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        load_dotenv()
        timeout = require_env_float("REQUEST_TIMEOUT_SECONDS")
        _client = Groq(api_key=require_env("GROQ_API_KEY"), timeout=timeout)
        logger.info("Groq client configured (timeout=%.0fs).", timeout)
    return _client


def generate(prompt: str, model_name: str | None = None) -> str:
    client = _get_client()
    model_name = model_name or require_env("GROQ_MODEL")
    logger.info("Calling Groq model %r (prompt: %d chars)...", model_name, len(prompt))

    response = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
    )
    text = response.choices[0].message.content

    logger.info("Groq responded: %d chars", len(text))
    return text
