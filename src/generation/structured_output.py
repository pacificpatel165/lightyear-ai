"""
Structured-output prompting (Track E, Concept 27).

Gets reliable, typed JSON back from an LLM instead of free-form text - the
foundation Concepts 28 (quizzes) and 30 (flashcard extraction) build on.

Two real problems this solves, not just "ask for JSON nicely":
  - Models (especially small free ones) don't always follow format
    instructions perfectly - a raw json.loads() on the response is fragile.
    Pydantic (schema.model_validate_json()) gives back a typed object or a
    clear ValidationError naming exactly which field is wrong, instead of a
    silent mismatch discovered later.
  - Models frequently wrap JSON in a markdown code fence (```json ... ```)
    even when explicitly told not to - strip_code_fences() handles that
    before parsing, since it is a routine real-world quirk, not an edge case.

One retry (feeding the validation error back to the model) is attempted
before giving up - a pragmatic pattern for small models that occasionally
produce near-miss JSON. Still fails loudly (StructuredOutputError) rather
than returning anything unvalidated if both attempts fail, consistent with
this project's "fail loudly on bad state" convention (src/utils/env.py).
"""

from __future__ import annotations

import json
import logging
import re

from pydantic import BaseModel, ValidationError

from src.generation.llm_client import generate

logger = logging.getLogger(__name__)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class StructuredOutputError(Exception):
    """Raised when the LLM's response still doesn't validate against the schema after retrying."""


def strip_code_fences(text: str) -> str:
    """Removes a leading/trailing ```json ... ``` markdown fence, if present."""
    return _CODE_FENCE_RE.sub("", text).strip()


def _example_value_for_json_schema(field_schema: dict) -> object:
    """Builds a minimal placeholder value matching a JSON-schema-style type dict."""
    json_type = field_schema.get("type")
    if json_type == "string":
        return "<string>"
    if json_type == "integer":
        return 0
    if json_type == "number":
        return 0.0
    if json_type == "boolean":
        return True
    if json_type == "array":
        item_example = _example_value_for_json_schema(field_schema.get("items", {}))
        return [item_example, item_example]  # two items, so it reads as a list, not a single value
    if json_type == "object":
        return {
            name: _example_value_for_json_schema(sub_schema)
            for name, sub_schema in field_schema.get("properties", {}).items()
        }
    return "<value>"


def build_structured_prompt(instructions: str, schema: type[BaseModel]) -> str:
    """
    Appends a concrete example JSON *instance* (built from `schema`'s field
    types, with placeholder values) to `instructions` - not the abstract
    JSON Schema definition itself. A small model shown the schema
    definition (which already looks like plausible JSON, full of its own
    "properties"/"type" keys) is prone to echoing it back verbatim instead
    of producing a real instance from it - found via a live failure, see
    docs/decisions.md. An example to fill in is a more reliable pattern.
    """
    example = _example_value_for_json_schema(schema.model_json_schema())
    example_json = json.dumps(example, indent=2)
    return (
        f"{instructions}\n\n"
        "Respond with ONLY valid JSON in exactly this shape (replace every "
        "placeholder value with real content - do not copy the placeholders "
        "literally, no markdown code fences, no explanation before or "
        f"after):\n{example_json}"
    )


def generate_structured(prompt: str, schema: type[BaseModel], max_retries: int = 1) -> BaseModel:
    """
    Calls generate() and validates the response against `schema`, retrying
    up to `max_retries` times (feeding the validation error back to the
    model) if it fails. Raises StructuredOutputError if every attempt fails.
    """
    current_prompt = prompt
    last_error: Exception | None = None

    for attempt in range(max_retries + 1):
        raw = generate(current_prompt)
        cleaned = strip_code_fences(raw)
        try:
            result = schema.model_validate_json(cleaned)
            logger.info(
                "Structured output validated on attempt %d: %s", attempt + 1, schema.__name__
            )
            return result
        except ValidationError as exc:
            last_error = exc
            logger.warning(
                "Structured output failed validation on attempt %d/%d: %s",
                attempt + 1,
                max_retries + 1,
                exc,
            )
            current_prompt = (
                f"{prompt}\n\n"
                f"Your previous response was invalid: {exc}\n"
                "Return ONLY corrected, valid JSON matching the schema."
            )

    raise StructuredOutputError(
        f"LLM response did not validate against {schema.__name__} "
        f"after {max_retries + 1} attempt(s): {last_error}"
    )
