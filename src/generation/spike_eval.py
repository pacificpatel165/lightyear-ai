"""
Track S, Concept 8 tooling — batch-run docs/eval-questions.md through the
full spike loop (retrieve + generate) instead of one command per question.

Usage:
    uv run python -m src.generation.spike_eval

Writes a dated results file to evals/ragas_runs/ (gitignored — local run
history, not committed). This is spike-level convenience tooling, not the
real test suite: Track B/C/D add actual pytest tests (chunker unit tests,
a full retrieval sweep, mocked generation tests) once the naive spike
pieces are replaced with real implementations worth locking in with tests.
"""

from __future__ import annotations

import datetime
import logging
from pathlib import Path

from src.generation.llm_client import generate
from src.generation.prompt import NO_CONTEXT_MESSAGE, build_prompt, validate_citations
from src.retrieval.retriever import retrieve_configured
from src.utils.env import require_env
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

# Mirrors docs/eval-questions.md — keep the two in sync by hand for now;
# a real synced source is a Track B/C concern, not a spike one.
EVAL_QUESTIONS = [
    {
        "id": 1,
        "question": "How far is Proxima Centauri from Earth?",
        "expect_chunk_prefix": "proxima-centauri",
        "expect_keyword": "4.24",
    },
    {
        "id": 2,
        "question": "What is a light-year actually measuring — time or distance?",
        "expect_chunk_prefix": "light-year",
        "expect_keyword": "distance",
    },
    {
        "id": 3,
        "question": "What type of star is the Sun?",
        "expect_chunk_prefix": "the-sun",
        "expect_keyword": "G-type",
    },
    {
        "id": 4,
        "question": "What causes the Moon's phases?",
        "expect_chunk_prefix": "moon-phases",
        "expect_keyword": "angle",
    },
    {
        "id": 5,
        "question": "How long is a day on Mars compared to Earth?",
        "expect_chunk_prefix": "mars-basics",
        "expect_keyword": "24 hours",
    },
    {
        "id": 6,
        "question": "How far is the Andromeda galaxy from Earth?",
        "expect_decline": True,
    },
]


def _current_provider_and_model() -> tuple[str, str]:
    """Reads which provider/model llm_client.generate() will actually use, from .env."""
    provider = require_env("GENERATION_PROVIDER").strip().lower()
    model = require_env("GROQ_MODEL") if provider == "groq" else require_env("GEMINI_MODEL")
    return provider, model


def _check(
    q: dict, top_chunk_id: str, answer: str, hallucinated_citations: list[str]
) -> tuple[bool, str]:
    citation_ok = not hallucinated_citations
    citation_note = "" if citation_ok else f" | citations=BAD {hallucinated_citations}"

    if q.get("expect_decline"):
        declined = "don't know" in answer.lower() or "do not know" in answer.lower()
        detail = "declined as expected" if declined else "did NOT decline — possible hallucination"
        return (declined and citation_ok), detail + citation_note

    chunk_ok = top_chunk_id.startswith(q["expect_chunk_prefix"])
    keyword_ok = q["expect_keyword"].lower() in answer.lower()
    detail = f"chunk={'ok' if chunk_ok else 'WRONG'} keyword={'ok' if keyword_ok else 'MISSING'}"
    return (chunk_ok and keyword_ok and citation_ok), detail + citation_note


def main() -> None:
    configure_logging()
    provider, model = _current_provider_and_model()
    logger.info("Running eval with provider=%s model=%s", provider, model)

    results = []

    for q in EVAL_QUESTIONS:
        chunks = retrieve_configured(q["question"], top_k=3)
        top_chunk_id = chunks[0]["chunk_id"] if chunks else ""

        if not chunks:
            logger.info(
                "No chunks retrieved for #%d - skipping the LLM call (Concept 23).", q["id"]
            )
            answer = NO_CONTEXT_MESSAGE
            hallucinated = []
        else:
            prompt = build_prompt(q["question"], chunks)
            answer = generate(prompt)
            hallucinated = validate_citations(answer, chunks)

        passed, detail = _check(q, top_chunk_id, answer, hallucinated)
        results.append(
            {
                **q,
                "top_chunk_id": top_chunk_id,
                "answer": answer,
                "passed": passed,
                "detail": detail,
            }
        )
        logger.info(
            "[%s] #%d %s -> %s", "PASS" if passed else "FAIL", q["id"], q["question"], detail
        )

    passed_count = sum(r["passed"] for r in results)
    logger.info("Eval complete: %d/%d passed", passed_count, len(results))

    _write_results_file(results, passed_count, provider, model)


def _write_results_file(results: list[dict], passed_count: int, provider: str, model: str) -> None:
    out_dir = Path("evals/ragas_runs")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    # Provider in the filename too, so runs from different providers/models
    # are easy to tell apart and compare at a glance in the directory listing.
    out_path = out_dir / f"{stamp}_{provider}_spike_eval.md"

    lines = [
        f"# Spike eval run — {stamp}",
        "",
        f"- **Provider:** {provider}",
        f"- **Model:** {model}",
        f"- **Result:** {passed_count}/{len(results)} passed",
        "",
        "| # | Question | Result | Detail | Top chunk | Answer |",
        "|---|----------|--------|--------|-----------|--------|",
    ]
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        answer_preview = r["answer"].replace("\n", " ")[:100]
        lines.append(
            f"| {r['id']} | {r['question']} | {status} | {r['detail']} | "
            f"{r.get('top_chunk_id', '')} | {answer_preview} |"
        )

    out_path.write_text("\n".join(lines) + "\n")
    logger.info("Wrote results to %s", out_path)


if __name__ == "__main__":
    main()
