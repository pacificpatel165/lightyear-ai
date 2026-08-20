#!/usr/bin/env python3
"""
Config-driven developer runner - project tooling, not a numbered concept.

Always the same command:

    uv run python dev.py

What runs is controlled entirely by .env.test (copy from
.env.test.example), organized by this project's own tracks (B: ingestion,
C: retrieval, D: generation, E: features) - each track has its own
ENABLED gate plus independent UNIT / INTEGRATION / live-LLM-check toggles,
so e.g. "only Track C, integration tests only" is one small edit, not a
CLI incantation. No arguments, ever - change .env.test, re-run the same
command.
"""

from __future__ import annotations

import os
import subprocess
import sys

from dotenv import load_dotenv

_TEST_ENV_PATH = ".env.test"


class _Color:
    """ANSI escape codes - one per output category, so the run is scannable at a glance."""

    TRACK = "\033[1;96m"  # bold bright cyan - track headers
    UNIT = "\033[94m"  # bright blue - fast, mocked tests
    INTEGRATION = "\033[38;5;208m"  # orange (256-color) - real embedding/Chroma/SQLite I/O
    DEV = "\033[95m"  # bright magenta - live checks (LLM calls, benchmark, recommendations)
    RESET = "\033[0m"


def _supports_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR", "") == ""


def _c(text: str, color: str) -> str:
    return f"{color}{text}{_Color.RESET}" if _supports_color() else text


TRACK_B_UNIT_FILES = ["tests/test_chunker.py"]
TRACK_B_INTEGRATION_FILES = [
    "tests/test_ingestion_pipeline_integration.py",
    "tests/test_build_index.py",
]

TRACK_C_FILES = [
    "tests/test_retrieval.py",
    "tests/test_hybrid_retriever.py",
    "tests/test_reranker.py",
]

TRACK_D_UNIT_FILES = [
    "tests/test_prompt.py",
    "tests/test_session.py",
    "tests/test_structured_output.py",
]

TRACK_E_UNIT_FILES = [
    "tests/test_quiz.py",
    "tests/test_sm2.py",
    "tests/test_flashcard.py",
    "tests/test_recommendations.py",
]
TRACK_E_INTEGRATION_FILES = ["tests/test_flashcard_store.py"]

TRACK_F_UNIT_FILES = ["tests/test_api.py", "tests/test_rate_limit.py", "tests/test_llm_client.py"]


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def _value(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _apply_overrides() -> None:
    provider = _value("TEST_PROVIDER")
    retrieval = _value("TEST_RETRIEVAL")
    if provider:
        os.environ["GENERATION_PROVIDER"] = provider
        print(f"[dev.py] GENERATION_PROVIDER overridden to {provider!r} (from .env.test)")
    if retrieval:
        os.environ["RETRIEVAL_STRATEGY"] = retrieval
        print(f"[dev.py] RETRIEVAL_STRATEGY overridden to {retrieval!r} (from .env.test)")


def _run_pytest(files: list[str], marker_expr: str | None) -> None:
    cmd = [sys.executable, "-m", "pytest", "-v", *files]
    if marker_expr:
        cmd += ["-m", marker_expr]
    subprocess.run(cmd, check=False)


def _run_ask() -> None:
    from src.generation.spike_generate import main

    question = _value("TRACK_D_LLM_QUESTION")
    sys.argv = ["spike_generate.py", question] if question else ["spike_generate.py"]
    main()


def _run_eval() -> None:
    from src.generation.spike_eval import main

    main()


def _run_chat() -> None:
    from src.generation.spike_chat import main

    main()


def _run_quiz() -> None:
    from src.features.spike_quiz import main

    topic = _value("TRACK_E_LLM_TOPIC")
    sys.argv = ["spike_quiz.py", topic] if topic else ["spike_quiz.py"]
    main()


def _run_flashcard_create() -> None:
    from src.features.spike_flashcard_create import main

    topic = _value("TRACK_E_LLM_TOPIC")
    sys.argv = ["spike_flashcard_create.py", topic] if topic else ["spike_flashcard_create.py"]
    main()


def _run_flashcard_review() -> None:
    from src.features.spike_flashcard_review import main

    main()


def _run_benchmark() -> None:
    from src.retrieval.retrieval_benchmark import main

    main()


def _run_recommendations() -> None:
    from src.features.spike_recommendations import main

    main()


def _run_ragas() -> None:
    from evals.run_ragas import main

    limit = _value("TRACK_F_RAGAS_LIMIT")
    sys.argv = ["run_ragas.py", limit] if limit else ["run_ragas.py"]
    main()


def _run_track_b() -> None:
    if not _flag("TRACK_B_ENABLED"):
        return
    print(_c("\n=== Track B: Ingestion ===", _Color.TRACK))
    if _flag("TRACK_B_UNIT"):
        print(_c("--- unit ---", _Color.UNIT))
        _run_pytest(TRACK_B_UNIT_FILES, None)
    if _flag("TRACK_B_INTEGRATION"):
        print(_c("--- integration ---", _Color.INTEGRATION))
        _run_pytest(TRACK_B_INTEGRATION_FILES, None)


def _run_track_c() -> None:
    if not _flag("TRACK_C_ENABLED"):
        return
    print(_c("\n=== Track C: Retrieval ===", _Color.TRACK))
    if _flag("TRACK_C_UNIT"):
        print(_c("--- unit ---", _Color.UNIT))
        _run_pytest(TRACK_C_FILES, "not integration")
    if _flag("TRACK_C_INTEGRATION"):
        print(_c("--- integration ---", _Color.INTEGRATION))
        _run_pytest(TRACK_C_FILES, "integration")
    if _flag("TRACK_C_BENCHMARK"):
        print(_c("--- benchmark (live, no LLM) ---", _Color.DEV))
        _run_benchmark()


_TRACK_D_ACTIONS = {"ask": _run_ask, "eval": _run_eval, "chat": _run_chat}


def _run_track_d() -> None:
    if not _flag("TRACK_D_ENABLED"):
        return
    print(_c("\n=== Track D: Generation ===", _Color.TRACK))
    if _flag("TRACK_D_UNIT"):
        print(_c("--- unit ---", _Color.UNIT))
        _run_pytest(TRACK_D_UNIT_FILES, None)
    if _flag("TRACK_D_LLM"):
        action = _value("TRACK_D_LLM_ACTION", "ask")
        run_fn = _TRACK_D_ACTIONS.get(action)
        if run_fn is None:
            print(
                f"[dev.py] Unknown TRACK_D_LLM_ACTION {action!r} "
                "(expected ask|eval|chat) - skipping."
            )
        else:
            print(_c(f"--- live LLM check: {action} ---", _Color.DEV))
            run_fn()


_TRACK_E_ACTIONS = {
    "quiz": _run_quiz,
    "flashcard_create": _run_flashcard_create,
    "flashcard_review": _run_flashcard_review,
}


def _run_track_e() -> None:
    if not _flag("TRACK_E_ENABLED"):
        return
    print(_c("\n=== Track E: Features ===", _Color.TRACK))
    if _flag("TRACK_E_UNIT"):
        print(_c("--- unit ---", _Color.UNIT))
        _run_pytest(TRACK_E_UNIT_FILES, None)
    if _flag("TRACK_E_INTEGRATION"):
        print(_c("--- integration ---", _Color.INTEGRATION))
        _run_pytest(TRACK_E_INTEGRATION_FILES, None)
    if _flag("TRACK_E_RECOMMENDATIONS"):
        print(_c("--- recommendations (live, no LLM) ---", _Color.DEV))
        _run_recommendations()
    if _flag("TRACK_E_LLM"):
        action = _value("TRACK_E_LLM_ACTION", "quiz")
        run_fn = _TRACK_E_ACTIONS.get(action)
        if run_fn is None:
            print(
                f"[dev.py] Unknown TRACK_E_LLM_ACTION {action!r} "
                "(expected quiz|flashcard_create|flashcard_review) - skipping."
            )
        else:
            print(_c(f"--- live LLM check: {action} ---", _Color.DEV))
            run_fn()


def _run_track_f() -> None:
    if not _flag("TRACK_F_ENABLED"):
        return
    print(_c("\n=== Track F: API & Evaluation ===", _Color.TRACK))
    if _flag("TRACK_F_UNIT"):
        print(_c("--- unit ---", _Color.UNIT))
        _run_pytest(TRACK_F_UNIT_FILES, None)
    if _flag("TRACK_F_RAGAS"):
        print(_c("--- RAGAS eval (live, real LLM calls: generation + Groq judge) ---", _Color.DEV))
        _run_ragas()


def main() -> None:
    if not os.path.exists(_TEST_ENV_PATH):
        print(
            f"No {_TEST_ENV_PATH} found. Copy .env.test.example to {_TEST_ENV_PATH}, "
            "turn on the tracks/steps you want, then re-run: uv run python dev.py"
        )
        return

    load_dotenv(_TEST_ENV_PATH, override=True)
    _apply_overrides()

    if not any(_flag(f"TRACK_{t}_ENABLED") for t in "BCDEF"):
        print("No track is enabled in .env.test (all TRACK_*_ENABLED are false). Nothing to do.")
        return

    print(_c("=== dev.py: running tracks enabled in .env.test ===", _Color.TRACK))
    _run_track_b()
    _run_track_c()
    _run_track_d()
    _run_track_e()
    _run_track_f()
    print(_c("\n=== dev.py: done ===", _Color.TRACK))


if __name__ == "__main__":
    main()
