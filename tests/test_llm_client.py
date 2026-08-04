"""
Concept 39 — unit tests for llm_client's per-provider call counter.

Mocks groq_client.generate/gemini_client.generate at the llm_client module
boundary (same "patch where it's used" pattern as test_quiz.py) - no real
LLM call, no real quota spent.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest

from src.generation import llm_client


@pytest.fixture(autouse=True)
def _reset_counts():
    llm_client.reset_call_counts()
    yield
    llm_client.reset_call_counts()


def test_get_call_counts_starts_at_zero():
    assert llm_client.get_call_counts() == {"groq": 0, "gemini": 0}


def test_generate_increments_the_configured_provider(monkeypatch):
    monkeypatch.setenv("GENERATION_PROVIDER", "groq")
    monkeypatch.setenv("SKIP_LLM_CALLS", "false")
    monkeypatch.setattr(llm_client.groq_client, "generate", Mock(return_value="an answer"))

    llm_client.generate("a prompt")

    assert llm_client.get_call_counts()["groq"] == 1
    assert llm_client.get_call_counts()["gemini"] == 0


def test_generate_increments_gemini_when_configured(monkeypatch):
    monkeypatch.setenv("GENERATION_PROVIDER", "gemini")
    monkeypatch.setenv("SKIP_LLM_CALLS", "false")
    monkeypatch.setattr(llm_client.gemini_client, "generate", Mock(return_value="an answer"))

    llm_client.generate("a prompt")

    assert llm_client.get_call_counts()["gemini"] == 1
    assert llm_client.get_call_counts()["groq"] == 0


def test_multiple_calls_accumulate(monkeypatch):
    monkeypatch.setenv("GENERATION_PROVIDER", "groq")
    monkeypatch.setenv("SKIP_LLM_CALLS", "false")
    monkeypatch.setattr(llm_client.groq_client, "generate", Mock(return_value="an answer"))

    llm_client.generate("prompt one")
    llm_client.generate("prompt two")
    llm_client.generate("prompt three")

    assert llm_client.get_call_counts()["groq"] == 3


def test_skip_llm_calls_does_not_increment_counter(monkeypatch):
    monkeypatch.setenv("GENERATION_PROVIDER", "groq")
    monkeypatch.setenv("SKIP_LLM_CALLS", "true")
    fake_generate = Mock(return_value="an answer")
    monkeypatch.setattr(llm_client.groq_client, "generate", fake_generate)

    llm_client.generate("a prompt")

    fake_generate.assert_not_called()
    assert llm_client.get_call_counts() == {"groq": 0, "gemini": 0}


def test_reset_call_counts_zeroes_everything(monkeypatch):
    monkeypatch.setenv("GENERATION_PROVIDER", "groq")
    monkeypatch.setenv("SKIP_LLM_CALLS", "false")
    monkeypatch.setattr(llm_client.groq_client, "generate", Mock(return_value="an answer"))
    llm_client.generate("a prompt")

    llm_client.reset_call_counts()

    assert llm_client.get_call_counts() == {"groq": 0, "gemini": 0}
