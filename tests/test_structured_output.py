"""
Concept 27 — unit tests for structured-output prompting.

generate() (the real LLM call) is always mocked here via unittest.mock.Mock,
combined with monkeypatch to swap it into structured_output.py's namespace -
these tests are about the parsing/validation/retry logic, not live model
behavior, so no real API call should ever happen in this file.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from pydantic import BaseModel

from src.generation import structured_output
from src.generation.structured_output import (
    StructuredOutputError,
    build_structured_prompt,
    generate_structured,
    strip_code_fences,
)


class _ExampleAnswer(BaseModel):
    answer: str
    confidence: str


VALID_JSON = '{"answer": "4.24 light-years", "confidence": "high"}'


# --- strip_code_fences ---


def test_strip_code_fences_removes_json_fence():
    fenced = f"```json\n{VALID_JSON}\n```"
    assert strip_code_fences(fenced) == VALID_JSON


def test_strip_code_fences_removes_plain_fence():
    fenced = f"```\n{VALID_JSON}\n```"
    assert strip_code_fences(fenced) == VALID_JSON


def test_strip_code_fences_leaves_unfenced_json_unchanged():
    assert strip_code_fences(VALID_JSON) == VALID_JSON


# --- build_structured_prompt ---


def test_build_structured_prompt_includes_instructions_and_schema_fields():
    prompt = build_structured_prompt("Answer the question.", _ExampleAnswer)

    assert "Answer the question." in prompt
    assert "answer" in prompt
    assert "confidence" in prompt


# --- generate_structured ---


def test_generate_structured_returns_validated_object_on_first_success(monkeypatch):
    mock_generate = Mock(return_value=VALID_JSON)
    monkeypatch.setattr(structured_output, "generate", mock_generate)

    result = generate_structured("some prompt", _ExampleAnswer)

    assert isinstance(result, _ExampleAnswer)
    assert result.answer == "4.24 light-years"
    assert mock_generate.call_count == 1


def test_generate_structured_strips_code_fence_before_validating(monkeypatch):
    fenced = f"```json\n{VALID_JSON}\n```"
    monkeypatch.setattr(structured_output, "generate", Mock(return_value=fenced))

    result = generate_structured("some prompt", _ExampleAnswer)

    assert result.confidence == "high"


def test_generate_structured_retries_once_then_succeeds(monkeypatch):
    mock_generate = Mock(side_effect=["not valid json at all", VALID_JSON])
    monkeypatch.setattr(structured_output, "generate", mock_generate)

    result = generate_structured("some prompt", _ExampleAnswer, max_retries=1)

    assert result.answer == "4.24 light-years"
    assert mock_generate.call_count == 2
    # The retry prompt should include the validation error, so the model
    # gets a chance to actually fix what was wrong.
    retry_prompt = mock_generate.call_args_list[1].args[0]
    assert "invalid" in retry_prompt.lower()


def test_generate_structured_raises_after_exhausting_retries(monkeypatch):
    mock_generate = Mock(return_value="still not valid json")
    monkeypatch.setattr(structured_output, "generate", mock_generate)

    with pytest.raises(StructuredOutputError):
        generate_structured("some prompt", _ExampleAnswer, max_retries=1)

    assert mock_generate.call_count == 2  # initial attempt + 1 retry, then give up
