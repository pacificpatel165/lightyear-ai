"""Smoke test: confirms the project environment and package structure are wired up.

Replace/extend this once real ingestion/retrieval/generation code exists. Per
CLAUDE.md conventions, prefer small, focused unit tests alongside each pipeline
module (e.g. tests/test_ingestion.py, tests/test_retrieval.py) plus a handful
of integration tests that run a full ask-a-question loop against a fixed,
small fixture corpus (not live API calls, to avoid burning free-tier quota).
"""

import src


def test_src_package_importable():
    """`src` should be importable as a package once dependencies are installed."""
    assert src is not None


def test_placeholder_pipeline_not_yet_implemented():
    """
    Placeholder to remind future-you this suite is intentionally thin.

    TODO once Phase 1 lands:
      - tests/test_ingestion.py: chunking produces expected chunk counts/boundaries
      - tests/test_retrieval.py: known query returns the expected chunk from a fixture corpus
      - tests/test_generation.py: prompt formatting includes citations; mock the LLM call
      - tests/test_integration_rag_loop.py: end-to-end ask/answer against docs/eval-questions.md
        using a small fixture corpus, mocking the LLM to avoid live API calls
    """
    assert True
