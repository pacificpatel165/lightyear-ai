"""
Retrieval strategy benchmark (Track C, Concept 21).

Runs docs/eval-questions.md through all three retrieval strategies (vector,
hybrid, reranked) against the same freshly-ingested corpus, and measures
two things per strategy:
  - accuracy: did the top-1 hit come from the expected source document
  - latency: average per-query wall-clock time, in milliseconds

This is what RETRIEVAL_STRATEGY in .env should actually be set to isn't a
guess - each added feature (Concept 19's BM25 fusion, Concept 20's
reranking) costs real CPU time, so the point is to measure whether the
accuracy gain is worth the latency cost, not assume it.

Usage:
    uv run python -m src.retrieval.retrieval_benchmark

Writes a dated report to evals/retrieval_runs/ (gitignored - local run
history, not committed, same convention as evals/ragas_runs/).

No LLM calls anywhere in this script - retrieval-only, so it's free and
fast to re-run after any retrieval change, unlike spike_eval.py.
"""

from __future__ import annotations

import datetime
import logging
import time
from pathlib import Path

from src.ingestion.build_index import build_index
from src.retrieval.retriever import hybrid_retrieve, retrieve, retrieve_reranked
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

# Mirrors docs/eval-questions.md - keep the two in sync by hand, same
# convention already used in spike_eval.py.
QUESTIONS = [
    ("How far is Proxima Centauri from Earth?", "proxima-centauri"),
    ("What is a light-year actually measuring — time or distance?", "light-year"),
    ("What type of star is the Sun?", "the-sun"),
    ("What causes the Moon's phases?", "moon-phases"),
    ("How long is a day on Mars compared to Earth?", "mars-basics"),
    ("Which spacecraft have visited Saturn?", "saturn-exploration"),
    (
        "How do scientists detect a black hole if it doesn't give off light?",
        "black-holes",
    ),
    ("How do scientists mainly find exoplanets?", "exoplanets"),
    ("How long is one day on Saturn?", "saturn-facts"),
    ("About how many confirmed moons does Saturn have?", "saturn-moons"),
    (
        "Where in the Milky Way is our solar system located?",
        "solar-system-exploration",
    ),
    # Known ambiguity (Concept 57, docs/eval-questions.md #12): galaxies-basics
    # states a genuinely different rotation period (~240M years) than this
    # doc's ~200M years - both are real sources. A FAIL here that names
    # galaxies-basics as the top hit is a corpus-level disagreement, not a
    # retrieval bug; this benchmark's single-expected-doc check can't
    # represent "either is correct."
    (
        "How long does it take the Milky Way to complete one full rotation?",
        "galaxies-milky-way-esa",
    ),
    ("How far is the Andromeda galaxy from Earth?", "galaxies-andromeda-star-formation"),
    (
        "How did the Milky Way's earliest large merger with another galaxy get discovered?",
        "galaxies-milky-way-nasa",
    ),
]

STRATEGIES = {
    "vector": lambda q: retrieve(q, top_k=3),
    "hybrid": lambda q: hybrid_retrieve(q, top_k=3),
    "reranked": lambda q: retrieve_reranked(q, top_k=3),
}


def _benchmark_strategy(name: str, retrieve_fn) -> dict:
    # One untimed warm-up call first: the embedder/reranker are lazy
    # singletons, so the first real call would otherwise include one-time
    # model-loading cost and unfairly skew that strategy's latency average.
    retrieve_fn(QUESTIONS[0][0])

    per_question = []
    for question, expected_doc_id in QUESTIONS:
        start = time.perf_counter()
        hits = retrieve_fn(question)
        elapsed_ms = (time.perf_counter() - start) * 1000

        top_doc_id = hits[0]["doc_id"] if hits else None
        passed = top_doc_id == expected_doc_id
        per_question.append(
            {
                "question": question,
                "expected_doc_id": expected_doc_id,
                "top_doc_id": top_doc_id,
                "passed": passed,
                "latency_ms": elapsed_ms,
            }
        )
        logger.info(
            "  [%s] %-6s %-45s -> %-20s (%.1fms)",
            name,
            "PASS" if passed else "FAIL",
            question,
            top_doc_id,
            elapsed_ms,
        )

    accuracy = sum(r["passed"] for r in per_question) / len(per_question)
    avg_latency_ms = sum(r["latency_ms"] for r in per_question) / len(per_question)
    return {
        "strategy": name,
        "accuracy": accuracy,
        "avg_latency_ms": avg_latency_ms,
        "questions": per_question,
    }


def main() -> None:
    configure_logging()

    logger.info("Ingesting fresh corpus into data/chroma_db/ for a fair, consistent benchmark...")
    build_index()

    results = []
    for name, retrieve_fn in STRATEGIES.items():
        logger.info("Benchmarking strategy: %s", name)
        results.append(_benchmark_strategy(name, retrieve_fn))

    for r in results:
        logger.info(
            "Summary [%s]: accuracy=%.0f%% avg_latency=%.1fms",
            r["strategy"],
            r["accuracy"] * 100,
            r["avg_latency_ms"],
        )

    _write_report(results)


def _write_report(results: list[dict]) -> None:
    out_dir = Path("evals/retrieval_runs")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out_path = out_dir / f"{stamp}_retrieval_benchmark.md"

    lines = [
        f"# Retrieval strategy benchmark — {stamp}",
        "",
        "| Strategy | Accuracy | Avg latency |",
        "|----------|----------|-------------|",
    ]
    for r in results:
        lines.append(
            f"| {r['strategy']} | {r['accuracy']*100:.0f}% | {r['avg_latency_ms']:.1f}ms |"
        )

    lines += ["", "## Per-question detail", ""]
    for r in results:
        lines.append(f"### {r['strategy']}")
        lines.append("")
        lines.append("| # | Question | Result | Expected | Got | Latency |")
        lines.append("|---|----------|--------|----------|-----|---------|")
        for i, q in enumerate(r["questions"], start=1):
            status = "PASS" if q["passed"] else "FAIL"
            lines.append(
                f"| {i} | {q['question']} | {status} | {q['expected_doc_id']} | "
                f"{q['top_doc_id']} | {q['latency_ms']:.1f}ms |"
            )
        lines.append("")

    out_path.write_text("\n".join(lines) + "\n")
    logger.info("Wrote benchmark report to %s", out_path)


if __name__ == "__main__":
    main()
