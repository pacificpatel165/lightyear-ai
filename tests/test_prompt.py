"""
Concept 24 — unit tests for prompt.py's formatting and citation-checking.

All pure-function tests, no LLM call and nothing mocked - build_prompt(),
extract_citations(), and validate_citations() take/return plain strings and
dicts, so there's nothing here that needs a fake model. A live spot-check
against docs/eval-questions.md (via spike_eval.py) is the complementary
manual step, not something pytest should be doing automatically (would
burn real API quota on every test run).
"""

from __future__ import annotations

from src.generation.prompt import (
    NO_CONTEXT_MESSAGE,
    build_prompt,
    extract_citations,
    validate_citations,
)

SAMPLE_CHUNKS = [
    {
        "chunk_id": "proxima-centauri-0",
        "doc_id": "proxima-centauri",
        "text": "Proxima Centauri is 4.24 light-years away.",
    },
    {
        "chunk_id": "the-sun-0",
        "doc_id": "the-sun",
        "text": "The Sun is a G-type main-sequence star.",
    },
]


# --- build_prompt ---


def test_build_prompt_includes_question_and_chunk_text():
    prompt = build_prompt("How far is Proxima Centauri?", SAMPLE_CHUNKS)

    assert "How far is Proxima Centauri?" in prompt
    assert "Proxima Centauri is 4.24 light-years away." in prompt
    assert "The Sun is a G-type main-sequence star." in prompt


def test_build_prompt_lists_every_valid_chunk_id():
    prompt = build_prompt("some question", SAMPLE_CHUNKS)

    assert "proxima-centauri-0" in prompt
    assert "the-sun-0" in prompt


def test_build_prompt_handles_empty_chunks_without_error():
    # Callers are expected to skip build_prompt()/generate() entirely when
    # chunks is empty (see spike_generate.py/spike_eval.py) - but the
    # function itself should still degrade gracefully rather than crash.
    prompt = build_prompt("some question", [])

    assert "(none)" in prompt
    assert "some question" in prompt


# --- extract_citations ---


def test_extract_citations_finds_all_bracketed_ids():
    answer = "The Sun is a G-type star [the-sun-0], unlike Proxima Centauri [proxima-centauri-0]."
    assert extract_citations(answer) == ["the-sun-0", "proxima-centauri-0"]


def test_extract_citations_no_citations_returns_empty_list():
    assert extract_citations("I don't know.") == []


def test_extract_citations_keeps_duplicates():
    answer = "As shown [chunk-a], and again [chunk-a]."
    assert extract_citations(answer) == ["chunk-a", "chunk-a"]


# --- validate_citations ---


def test_validate_citations_returns_empty_when_all_citations_are_known():
    answer = "The Sun is a G-type star [the-sun-0]."
    assert validate_citations(answer, SAMPLE_CHUNKS) == []


def test_validate_citations_flags_unknown_citation():
    answer = "The Sun is a G-type star [fake-chunk-99]."
    assert validate_citations(answer, SAMPLE_CHUNKS) == ["fake-chunk-99"]


def test_validate_citations_flags_only_the_unknown_ones_among_several():
    answer = "See [the-sun-0] and also [fake-chunk-99]."
    assert validate_citations(answer, SAMPLE_CHUNKS) == ["fake-chunk-99"]


def test_validate_citations_with_no_chunks_flags_any_citation_as_unknown():
    answer = "According to [some-chunk]."
    assert validate_citations(answer, []) == ["some-chunk"]


# --- NO_CONTEXT_MESSAGE ---


def test_no_context_message_would_be_recognized_as_a_decline():
    # spike_eval.py's _check() detects a decline by looking for "don't know"
    # / "do not know" in the answer text - this guards against
    # NO_CONTEXT_MESSAGE's wording drifting away from that heuristic.
    assert "don't know" in NO_CONTEXT_MESSAGE.lower()
