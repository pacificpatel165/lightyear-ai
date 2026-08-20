"""
RAGAS evaluation harness (Track F, Concept 37).

Runs the real retrieve -> generate pipeline against the 5 answerable
questions in docs/eval-questions.md (kept here as a Python list, not parsed
from markdown - see the Concept 37 design checkpoint in docs/decisions.md),
scores each answer with RAGAS's faithfulness / answer_relevancy /
context_precision metrics, and writes a dated report to evals/ragas_runs/
(never overwritten, so runs are comparable over time).

Question 6 (Andromeda, out-of-scope) is intentionally excluded - these
metrics score how well an answer uses retrieved context, which doesn't
apply to a correct-by-design decline. That behavior is already checked
separately by spike_eval.py's decline detection.

Judge LLM = Groq, model name read from .env's GROQ_MODEL rather than
hardcoded (avoids the code-constant/`.env` drift risk src/utils/env.py's
require_env() exists to prevent). Embeddings = local sentence-transformers -
never RAGAS's OpenAI defaults. A Gemini judge was tried and dropped: every
langchain-google-genai version compatible with this project's pinned
google-generativeai==0.8.3 needs langchain-core>=0.3, but ragas==0.1.20
pins langchain-core<0.3 - a real, unresolvable dependency conflict (found
via `uv sync`), not something worth an out-of-scope ragas upgrade to chase.
See docs/decisions.md. This makes real LLM calls (one generation call per
question, plus judge calls per question per metric) - a deliberate,
occasional action, not part of dev.py's routine flags.

Usage:
    uv run python -m evals.run_ragas      # all 5 questions
    uv run python -m evals.run_ragas 1    # first N only - cheap stability check
"""

from __future__ import annotations

import datetime
import logging
import sys
from pathlib import Path

from datasets import Dataset
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from ragas import evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import answer_relevancy, context_precision, faithfulness
from ragas.run_config import RunConfig
from src.generation.llm_client import generate
from src.generation.prompt import build_prompt
from src.retrieval.retriever import retrieve_configured
from src.utils.env import require_env
from src.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

_RUNS_DIR = Path("evals/ragas_runs")
_EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
_METRICS = [faithfulness, answer_relevancy, context_precision]

EVAL_QUESTIONS = [
    {
        "question": "How far is Proxima Centauri from Earth?",
        "ground_truth": "About 4.24 light-years from Earth.",
    },
    {
        "question": "What is a light-year actually measuring — time or distance?",
        "ground_truth": (
            "Distance — the distance light travels in one year (about 9.46 "
            "trillion km), not a unit of time."
        ),
    },
    {
        "question": "What type of star is the Sun?",
        "ground_truth": "A G-type main-sequence star, also called a yellow dwarf.",
    },
    {
        "question": "What causes the Moon's phases?",
        "ground_truth": (
            "The changing angle between the Sun, Earth, and the Moon as the Moon "
            "orbits Earth — not Earth's shadow."
        ),
    },
    {
        "question": "How long is a day on Mars compared to Earth?",
        "ground_truth": (
            "A Martian sol is about 24 hours 37 minutes, slightly longer than an " "Earth day."
        ),
    },
]


def _build_dataset(eval_questions: list[dict]) -> Dataset:
    """Runs the real pipeline for each question, collecting what RAGAS needs to score it."""
    questions, answers, contexts, ground_truths = [], [], [], []

    for item in eval_questions:
        question = item["question"]
        chunks = retrieve_configured(question, top_k=3)
        prompt = build_prompt(question, chunks)
        answer = generate(prompt)

        questions.append(question)
        answers.append(answer)
        contexts.append([c["text"] for c in chunks])
        ground_truths.append(item["ground_truth"])
        logger.info("Collected answer for %r (%d chunk(s) retrieved)", question, len(chunks))

    return Dataset.from_dict(
        {
            "question": questions,
            "answer": answers,
            "contexts": contexts,
            "ground_truth": ground_truths,
        }
    )


def _judge_llm() -> LangchainLLMWrapper:
    return LangchainLLMWrapper(
        ChatGroq(model=require_env("GROQ_MODEL"), api_key=require_env("GROQ_API_KEY"))
    )


def _judge_embeddings() -> LangchainEmbeddingsWrapper:
    return LangchainEmbeddingsWrapper(HuggingFaceEmbeddings(model_name=_EMBEDDING_MODEL_NAME))


def _format_cell(value) -> str:
    """
    Renders one table cell as a single markdown-safe line.

    "contexts" is a list of chunk texts - str()'ing it directly produces
    pandas/numpy's own multi-line array repr (one chunk per physical line),
    which embeds raw newlines inside what must be a single table cell and
    visually shatters one logical row into several when the raw file is
    read - found from a live run, not guessed. Every list-like value gets
    flattened to one line here; any stray newline or "|" in a plain string
    (either could still break a markdown table row) is escaped too.
    """
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (list, tuple)):
        text = " <br> ".join(f"[{i}] {item}" for i, item in enumerate(value))
    else:
        text = str(value)
    return text.replace("\n", " ").replace("|", "\\|")


def _render_markdown_table(df) -> str:
    """Plain manual markdown table (avoids adding a `tabulate` dependency
    just for df.to_markdown())."""
    columns = list(df.columns)
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(_format_cell(row[c]) for c in columns) + " |")
    return "\n".join(lines)


def main() -> None:
    configure_logging()

    # Optional: uv run python -m evals.run_ragas 1  -> only the first N
    # questions. Useful for a cheap stability check before spending a full
    # run's worth of Groq calls - each question means several judge calls
    # per metric (faithfulness decomposes the answer into statements and
    # verifies each one; answer_relevancy generates multiple reverse
    # questions), so 5 questions is really dozens of calls, not 5.
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    questions = EVAL_QUESTIONS[:limit] if limit else EVAL_QUESTIONS

    logger.info(
        "Building eval dataset: %d question(s) - real retrieval + generation calls", len(questions)
    )
    dataset = _build_dataset(questions)

    judge_model = require_env("GROQ_MODEL")
    logger.info(
        "Running RAGAS (judge=groq/%s, embeddings=local/%s)...", judge_model, _EMBEDDING_MODEL_NAME
    )
    result = evaluate(
        dataset,
        metrics=_METRICS,
        llm=_judge_llm(),
        embeddings=_judge_embeddings(),
        # max_workers=1: fully serialized, one judge call at a time - even
        # 3 concurrent judge calls (each metric itself fires multiple calls
        # internally) was enough to trigger Groq's free-tier
        # requests-per-minute limit repeatedly, and most retries didn't
        # recover within the default 180s per-job timeout (found via a live
        # run - 12/15 jobs died as TimeoutError, not a content failure).
        # timeout=300: gives Groq's own backoff retries real room to
        # recover from a 429 instead of the job timing out mid-retry.
        run_config=RunConfig(max_workers=1, timeout=300),
    )
    df = result.to_pandas()

    _RUNS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out_path = _RUNS_DIR / f"{timestamp}.md"

    lines = [
        f"# RAGAS run — {timestamp}",
        "",
        f"Judge: groq/{judge_model} — Embeddings: local/{_EMBEDDING_MODEL_NAME}",
        "",
        _render_markdown_table(df),
        "",
        "## Averages",
        "",
    ]
    for metric in ("faithfulness", "answer_relevancy", "context_precision"):
        if metric in df.columns:
            lines.append(f"- {metric}: {df[metric].mean():.3f}")

    out_path.write_text("\n".join(lines) + "\n")
    print(f"Wrote {out_path}")
    logger.info("RAGAS run complete: %s", out_path)


if __name__ == "__main__":
    main()
