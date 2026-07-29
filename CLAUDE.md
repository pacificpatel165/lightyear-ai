# CLAUDE.md — LightYear AI

Context Claude Code should load at the start of every session in this repo.

## Project

LightYear AI: a production-ready, RAG-based AI assistant for astronomy. It answers natural-language astronomy questions using retrieved, cited knowledge, and supports quizzes, flashcards, and learning recommendations. This is a personal learning project — the explicit goal is to learn end-to-end RAG architecture and best practices, not just ship a feature.

Full roadmap: `docs/architecture.md`. Current phase and priorities: see `docs/decisions.md` and `docs/learning-log.md` (newest entry is at the top of the file — read that one first for current state).

**This is a teaching project.** Follow `docs/learning-plan.md` — one numbered concept at a time (learn → design → code → test → checkpoint), never a full phase at once. Don't jump ahead to a later concept even if it would be faster; the point is to build understanding alongside the code.

**This mimics real practice, it isn't a production build.** Optimize for learning-per-effort, not for production-grade confidence — see "This is a simulation of real practice, not a production build" in `docs/learning-plan.md` for what that means in practice (concise explanations by default, mocked tests over live API calls, no hardening that has no learning payoff).

## Hard constraints

- **Budget: $0/month.** Do not introduce paid services or SDKs that require a credit card without flagging it first. Default stack: local sentence-transformers embeddings, Chroma (dev) or Qdrant Cloud free tier, Google Gemini API free tier (**Flash-Lite model**, not Pro — Pro's free quota is only 5 RPM/100 req per day), Groq as backup, RAGAS for eval, FastAPI, Render free tier for any hosted demo.
- **Hardware: CPU-only.** Dev laptop has no usable GPU (integrated Radeon, ~512MB). Any local model work must run acceptably on CPU with 24GB RAM — don't suggest local 7B+ models expecting good speed; 1-3B models via Ollama are the ceiling for local generation.
- **Don't call the Claude API from application code.** Claude is used to build this project (via Claude Code / Cowork), not as the in-app generation model — that's Gemini/Groq/local models, to keep runtime cost at $0.

## Conventions

- Python 3.11+. `pyproject.toml` is the source of truth for dependencies and tool config (pytest, ruff); `requirements.txt` is a plain-pip fallback — regenerate it from `pyproject.toml` when dependencies change, don't edit the two independently.
- Folder layout: `src/ingestion`, `src/retrieval`, `src/generation`, `src/features`, `src/api`, `src/utils` (shared/cross-cutting helpers, e.g. logging config) — keep new code in the matching subfolder rather than a flat `src/`.
- Use Python's `logging` module (not bare `print`) for anything beyond a script's final human-readable output — call `configure_logging()` from `src/utils/logging_config.py` once at the top of each entry point's `main()`, then `logger = logging.getLogger(__name__)` per module. Log the meaningful state at each step (what was loaded, what was computed, what was stored/retrieved and its key values) so the data flow is visible when a script runs, not just when it fails.
- Every retrieval/prompting change should be checked against `docs/eval-questions.md`, not eyeballed on one example.
- Log evaluation runs with a date in `evals/ragas_runs/`; don't overwrite previous runs.
- Record any nontrivial architectural choice (vector DB, chunking strategy, reranker, etc.) as a new entry in `docs/decisions.md` with a one-paragraph rationale.
- Testing: add a `tests/test_<module>.py` unit test alongside every new pipeline module (not just at the end) — RAG bugs are usually silent (wrong retrieval), not crashes, so untested retrieval/generation code is effectively unverified. Add integration tests for full ask/answer flows against a small fixture corpus, with the LLM mocked so `pytest` never burns live API quota. Run `pytest` before considering a change done.

## When helping with this repo

- Prefer editing/extending existing modules over introducing new frameworks mid-project.
- If asked to change chunking, retrieval, or prompting, ask for (or use) the actual questions in `docs/eval-questions.md` to judge whether the change helped.
- If debugging retrieval quality, look at the actual retrieved chunks, not just the final answer.
