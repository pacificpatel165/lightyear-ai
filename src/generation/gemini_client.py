"""
Minimal Gemini client wrapper (Track S, Concept 7).

Crude on purpose: no retries, no rate-limit backoff, no streaming.

Model name comes from .env (GENERATION_MODEL), not hardcoded — Google can
and does deprecate model names for new API keys (gemini-2.5-flash-lite
returned a 404 "no longer available to new users" during development; see
docs/decisions.md). Reading it from .env means updating the model is a
config change, not a code change.

Set SKIP_LLM_CALLS=true in .env while iterating on chunking/embedding/
retrieval — anything upstream of generation — so you're not spending
Gemini free-tier quota on runs where the LLM's actual output doesn't
matter yet. Unset it (or set to false) when you actually need a real
answer to check grounding/citations.
"""

from __future__ import annotations

import logging
import os

import google.generativeai as genai
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

_FALLBACK_MODEL = "gemini-2.5-flash"  # used only if GENERATION_MODEL isn't set in .env
_configured = False

load_dotenv()  # so SKIP_LLM_CALLS is visible even when generate() skips _ensure_configured()


def _skip_llm_calls() -> bool:
    return os.environ.get("SKIP_LLM_CALLS", "false").strip().lower() == "true"


def _ensure_configured() -> None:
    global _configured
    if _configured:
        return
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY not set. Copy .env.example to .env and add your key "
            "(https://aistudio.google.com/apikey)."
        )
    genai.configure(api_key=api_key)
    _configured = True
    logger.info("Gemini client configured.")


def generate(prompt: str, model_name: str | None = None) -> str:
    if _skip_llm_calls():
        logger.warning(
            "SKIP_LLM_CALLS=true — not calling Gemini, GEMINI_API_KEY not used. "
            "Prompt was %d chars.", len(prompt),
        )
        return "[SKIP_LLM_CALLS=true] Gemini was not called. No real answer generated."

    _ensure_configured()
    model_name = model_name or os.environ.get("GENERATION_MODEL", _FALLBACK_MODEL)
    logger.info("Calling Gemini model %r (prompt: %d chars)...", model_name, len(prompt))

    model = genai.GenerativeModel(model_name)
    response = model.generate_content(prompt)
    text = response.text

    logger.info("Gemini responded: %d chars", len(text))
    return text
