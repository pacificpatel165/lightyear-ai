# CLAUDE.md — LightYear AI

Context Claude Code should load at the start of every session in this repo.

## Project

LightYear AI: a production-ready, RAG-based AI assistant for astronomy. It answers natural-language astronomy questions using retrieved, cited knowledge, and supports quizzes, flashcards, and learning recommendations. This is a personal learning project — the explicit goal is to learn end-to-end RAG architecture and best practices, not just ship a feature.

Full roadmap: `docs/architecture.md`. Current phase and priorities: see `docs/decisions.md` and `docs/learning-log.md` (newest entry is at the top of the file — read that one first for current state).

**This is a teaching project.** Follow `docs/learning-plan.md` — one numbered concept at a time (learn → design → code → test → checkpoint), never a full phase at once. Don't jump ahead to a later concept even if it would be faster; the point is to build understanding alongside the code.

**This mimics real practice, it isn't a production build.** Optimize for learning-per-effort, not for production-grade confidence — see "This is a simulation of real practice, not a production build" in `docs/learning-plan.md` for what that means in practice (concise explanations by default, mocked tests over live API calls, no hardening that has no learning payoff).

## Hard constraints

- **Budget: $0/month.** Do not introduce paid services or SDKs that require a credit card without flagging it first. Default stack: local sentence-transformers embeddings, Chroma (dev) or Qdrant Cloud free tier, **Groq (`openai/gpt-oss-20b`, 1,000 free req/day) as the default generation provider** via `src/generation/llm_client.py` — moved from `llama-3.1-8b-instant` (14,400 req/day) in Concept 59 for a meaningfully stronger 20B model, at the cost of a real 14x drop in daily headroom (verified against Groq's own rate-limits docs, not a blog estimate). Gemini's real free-tier limit for `gemini-2.5-flash` turned out to be only 20 req/day (confirmed by a live 429 error, not the 250/day originally researched; Flash-Lite is 404'd for new keys entirely), so Gemini is wired up but reserved for occasional spot-checks only (`GENERATION_PROVIDER=gemini` in `.env`). `gemini-3.5-flash-lite` (500 req/day per account dashboard) is the configured Gemini fallback model — Groq's 1,000/day still beats it, just not by the huge margin it used to. RAGAS for eval, FastAPI, Render free tier for any hosted demo. See `docs/decisions.md` for the full history — don't assume researched free-tier numbers are accurate; verify against the actual API error when quota behavior seems off.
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
- Manual runs (outside pytest): set `SKIP_LLM_CALLS=true` in `.env` while iterating on chunking/embedding/retrieval so those runs don't call any LLM — `src/generation/llm_client.py` returns a clearly-labeled stub instead. Only unset it when you actually need to see a real generated answer. Always call generation via `llm_client.generate()`, never `gemini_client`/`groq_client` directly, so the quota guard and provider switch stay centralized.
- Config that can change from outside your control (model names, provider choice, timeouts) belongs only in `.env`, never duplicated as a hardcoded fallback constant in code — a code-level default and `.env.example` silently drifting apart is exactly how the model-deprecation bugs happened this session. Use `src/utils/env.py`'s `require_env()`/`require_env_float()` to read required config and fail loudly (naming the missing var) rather than silently guessing a value.

## When helping with this repo

- Prefer editing/extending existing modules over introducing new frameworks mid-project.
- If asked to change chunking, retrieval, or prompting, ask for (or use) the actual questions in `docs/eval-questions.md` to judge whether the change helped.
- If debugging retrieval quality, look at the actual retrieved chunks, not just the final answer.
