# Decisions Log

One entry per nontrivial architectural choice — what was decided and why. Keeps you from re-litigating the same decision months later.

**Newest entries go on top**, same as `docs/learning-log.md`.

## Format

### YYYY-MM-DD — Short title
**Decision:** what was chosen.
**Why:** the reasoning, alternatives considered, tradeoffs accepted.

---

### 2026-08-04 — Track F, Concept 35: /ask is stateless — client round-trips history, not a server-side session store
**Decision:** `POST /ask` takes an optional `history: list[{role, content}]` in the request body and returns the updated history in the response, rather than the server keeping any session state keyed by a session id. The caller is responsible for passing the previous response's `history` back on the next call to continue a conversation.
**Why:** `src/generation/session.py` (Concept 25) was already designed as an in-memory list the *caller* owns, explicitly deferring real persistence to "a Track F/API concern" - this is that concern, resolved the simplest way that fits a single-user demo API: no session store, no cookies/tokens to manage, no cleanup-of-abandoned-sessions problem. A real multi-user product would need server-side sessions; out of scope here per the same "skip production hardening with no learning payoff" stance as the no-auth decision in Concept 34.

---

### 2026-08-04 — Track F, Concept 34: FastAPI route design — thin routes, sync handlers, no auth for v1
**Decision:** `src/api` will expose seven routes, each a thin wrapper around an existing module with no new business logic in the API layer itself: `POST /ask` (`retrieve_configured()` + `generate()` + citation validation), `POST /quiz` (`generate_quiz_question()`), `POST /flashcards` (`generate_flashcard()` + `flashcard_store.add_flashcard()`), `GET /flashcards/due` (`flashcard_store.get_due_flashcards()`), `POST /flashcards/{id}/review` (`flashcard_store.review_flashcard()`), `GET /recommendations` (`get_recommendations()`), `GET /health` (trivial liveness check). Existing Pydantic models (`QuizQuestion`, `Flashcard`) double as request/response schemas. Known raised exceptions (`ValueError` for no chunks, `StructuredOutputError`, unknown flashcard id) map to `HTTPException` with proper status codes rather than surfacing as 500s. Route handlers stay synchronous (no `async`/`await`) since the underlying Groq/Gemini clients and SQLite calls are already sync and FastAPI runs sync handlers in a threadpool automatically. No authentication for v1.
**Why:** "Thin routes" keeps the API a delivery mechanism, not a second place logic can drift from `src/generation`/`src/features` - consistent with the project's existing layering. Sync-over-async was a deliberate scope cut: introducing `async` here would mean also swapping to async HTTP/DB clients for any real benefit, which is a second concept with no learning payoff for this project's goals. No auth is a stated cut, not an oversight - single-user local/demo project.

---

### 2026-08-04 — dev.py: config-file-driven, organized by track, with pytest `integration` marker
**Decision:** `dev.py` (repo root) is invoked exactly one way, always - `uv run python dev.py`, no arguments ever. `.env.test` (copied from the committed `.env.test.example` template, gitignored like `.env`) controls everything, organized by this project's own Track B/C/D/E structure: each track has a `TRACK_X_ENABLED` gate, plus independent `TRACK_X_UNIT`/`TRACK_X_INTEGRATION` pytest toggles and (for D/E) a `TRACK_X_LLM` toggle with a `TRACK_X_LLM_ACTION` choosing which live script runs (Track D: ask/eval/chat; Track E: quiz/flashcard_create/flashcard_review; Track C gets its own `TRACK_C_BENCHMARK` instead, since retrieval has no LLM call but does have the benchmark as a real live check; Track B has no live-check flag at all, since ingestion never calls an LLM). `TEST_PROVIDER`/`TEST_RETRIEVAL` (blank by default) optionally override `GENERATION_PROVIDER`/`RETRIEVAL_STRATEGY` in-process for that run only. Also registered a pytest `integration` marker and tagged the tests that touch real embedding/Chroma/SQLite I/O - module-level on `test_ingestion_pipeline_integration.py`/`test_retrieval.py`/`test_flashcard_store.py`, per-function on `test_hybrid_retriever.py`/`test_reranker.py` since those mix fast fake-model tests with slower real-corpus regression tests.
**Why:** Iterated twice on direct feedback. First built as argparse CLI flags, corrected to a config file since a single unchanging command with declared, documented options (including explicit "unset/blank" as a real state) was the actual goal, not command-line arguments. Then refined again to track-level granularity, since flat "run all unit tests" didn't support "only Track C, integration only" without touching every other track too - grouping by this project's own existing track vocabulary (already familiar from `docs/learning-plan.md`) was the natural boundary, not an invented grouping. `dev.py`'s per-track functions pass explicit file lists to `pytest` combined with the `-m` marker filter, so a track like C (whose test files mix unit and integration tests) still splits correctly without needing every test physically separated into different files.

---

### 2026-08-03 — Flashcards: SQLite persistence, pure-function SM-2, separate from I/O
**Decision:** `src/features/sm2.py` (`sm2_update()`) is a pure function - ease factor, interval, repetitions, and a grade in, the new state out, zero database access. `src/features/flashcard_store.py` owns all SQLite I/O (`data/flashcards.db`, gitignored) and calls `sm2_update()` internally rather than embedding the algorithm inline. `src/features/flashcard.py` mirrors `quiz.py`'s pattern exactly for LLM-side extraction (structured output, citation-enumeration grounding, log-not-raise on an ungrounded citation).
**Why:** Designed deliberately in the Concept 29 checkpoint before writing code, not discovered afterward. Keeping the SM-2 math pure means it can be tested exhaustively and fast with plain numeric assertions (`tests/test_sm2.py`, 11 tests, no I/O) the same way `test_chunker.py` tests pure chunking logic - mixing in database calls would force every test through a real (or mocked) connection for no benefit, since the algorithm itself has nothing to do with persistence. SQLite over a JSON file specifically because `get_due_flashcards()` needs to answer "which cards are due today" as a real filtered query (`WHERE next_review_date <= ?`), which is both simpler to write correctly and closer to how this would scale past a handful of cards than loading everything into Python and filtering by hand.

---

### 2026-08-03 — Show the model an example instance, not the abstract JSON Schema
**Decision:** `build_structured_prompt()` now builds a concrete example JSON object (via a new `_example_value_for_json_schema()` helper, walking the schema's field types and producing typed placeholder values like `"<string>"`/`0`) instead of dumping `schema.model_json_schema()` (the abstract schema definition) into the prompt.
**Why:** Found via a real failure during Concept 28's first live quiz-generation run, not guessed - `llama-3.1-8b-instant` echoed the schema definition itself back as its "answer" (visible in the validation error: the returned JSON literally contained `"properties"`/`"type": "object"` keys). Showing a small model something that already looks like plausible JSON, described as "the schema to match," makes it prone to reproducing that object rather than producing a new instance from it. A separate, compounding bug: the schema was interpolated into the prompt as a raw Python dict (`f"...{schema_json}"`), rendering with single quotes - not even syntactically valid JSON, likely contributing to the first attempt's parse failure too. `json.dumps()` on a genuine example instance fixes both: valid JSON syntax, and a concrete "fill this in" shape instead of an abstract spec to interpret.

---

### 2026-08-03 — Structured output: Pydantic validation + one retry, fail loudly after that
**Decision:** Added `src/generation/structured_output.py` (`generate_structured()`) as the shared mechanism Concepts 28/30 will build on: validates an LLM response against a caller-supplied Pydantic schema via `model_validate_json()`, stripping a markdown code fence first if present, retrying once (feeding the validation error back into the prompt) on failure, and raising `StructuredOutputError` if it still doesn't validate after that. Made `pydantic` an explicit dependency (was already transitive via `chromadb`/`fastapi`).
**Why:** A raw `json.loads()` on an LLM response is fragile and gives poor error messages when a small free model's output drifts from the expected shape - Pydantic gives a typed object or a precise, field-level `ValidationError` instead. Code-fence stripping addresses an extremely common real-world quirk (models wrapping JSON in ` ```json ` even when told not to), not a rare edge case. One retry balances real model flakiness against unbounded retrying; failing loudly with a custom exception after that (rather than returning `None` or partial data) matches the project's established "fail loudly on bad state" convention from `src/utils/env.py`.

---

### 2026-08-01 — Two prompt-wording bugs found via a live multi-turn run, both fixed
**Decision:** Removed the `"...like [chunk-id]"` placeholder example from `build_prompt()`'s citation instruction, and added an explicit line telling the model the conversation history is background only and shouldn't limit what counts as answerable.
**Why:** Found via an actual `spike_chat.py` run, not inspection - turn 1's answer contained a stray `[chunk-id]` citation (flagged correctly by `validate_citations()`): `llama-3.1-8b-instant` had copied the instruction's literal placeholder text as if it were a real citation, since a generic bracketed example looks exactly like a plausible real one to a small model. Separately, turn 2 declined ("I don't know") despite the correct chunk (`moon-phases-0`) genuinely being present in the retrieved context - retrieval was correct, generation was overly conservative, likely from the added "Conversation so far" block (about Mars) plus multiple distractor chunks plus a strict "don't guess" instruction combining to bias the model toward declining under any ambiguity. Fixing the instruction wording (no confusable literal example, explicit "background only" framing) resolved both on the next run: clean citations, and the Moon follow-up correctly answered using `moon-phases-0`.
**Learned:** Small free models are noticeably more sensitive to exact prompt wording than the eval set's earlier 6/6 pass rate suggested - that run got lucky in the sense that its specific questions/wording didn't trigger either failure mode. A prompt that works on one eval set isn't provably robust; multi-turn conversation surfaced a class of prompt-shape sensitivity a single-shot eval never would have.

---

### 2026-08-01 — Accept, don't chase, a small-model ambiguity-resolution limitation
**Decision:** Added an explicit "prefer topic continuity for ambiguous references" instruction to `build_prompt()`'s history block, then stopped iterating further on this specific case once it produced only partial improvement.
**Why:** "What about the Moon?" after a Mars question is genuinely ambiguous (Earth's Moon vs. Mars's moons). Confirmed via the actual corpus and logs that this was never a retrieval or coverage gap - `mars-basics.txt` already contains "two small moons named Phobos and Deimos," and that chunk was the top-ranked hit in context. The added topic-continuity instruction was read and applied (the model's decline explicitly reasoned "this conversation was about Mars") but the model still failed to bridge "the Moon" (singular, ambiguous) to "moons" (plural, in the corpus text) - confirmed by "What about the Moons?" working correctly immediately after. This is a multi-hop reasoning limitation of a small, fast, free model (`llama-3.1-8b-instant`), not a fixable prompt or retrieval issue - further prompt engineering against this specific case would be chasing a model-capability ceiling, not a real bug. Documented as a known, honest limitation rather than hidden or oversold as solved, consistent with the project's "simulate real practice" goal over artificial confidence.

---

### 2026-08-01 — Session memory via cheap heuristic, not an LLM query-rewrite call
**Decision:** Added `src/generation/session.py` (in-memory `history` list, `build_retrieval_query()` folds the last user question into the retrieval query, `format_history_for_prompt()` formats recent turns for `build_prompt()`'s new optional `history_text` argument) and `spike_chat.py`, an interactive multi-turn loop.
**Why:** The standard production pattern for multi-turn RAG is a dedicated LLM call that rewrites a follow-up ("What about the Moon?") into a standalone question before retrieval. That doubles LLM calls per turn, which isn't worth it for a project explicitly optimizing for learning-per-effort over production robustness. String-concatenating the last user question into the retrieval query is a much cheaper approximation that still fixes the real problem (a bare follow-up embeds poorly on its own, per Concept 13) - not as precise as a real rewrite for complex multi-hop follow-ups, but sufficient for this corpus's simple question shapes. History is in-memory only, not persisted - real session storage is a Track F/API concern.

---

### 2026-08-01 — Citation validation is checked, not trusted; skip the LLM call when retrieval finds nothing
**Decision:** `prompt.py` now enumerates the exact valid chunk ids in the prompt text itself, and adds `extract_citations()`/`validate_citations()` so an answer's citations are checked against the real chunk ids after generation, not just requested via instruction. Also added `NO_CONTEXT_MESSAGE`; both `spike_generate.py` and `spike_eval.py` now check for an empty `chunks` list and use that constant directly instead of building a prompt and calling the LLM.
**Why:** The spike's original prompt only ever *asked* the model not to invent citations - nothing verified it afterward, so a hallucinated citation would have gone unnoticed unless someone happened to eyeball that specific answer. `validate_citations()` makes it a checked property instead, flagged in `spike_eval.py`'s eval report going forward. The empty-context case is fully deterministic (no chunks means no possible grounded answer), so trusting the LLM to reliably decline is both an unnecessary API call and a weaker guarantee than just skipping the call outright.

---

### 2026-07-30 — Retrieval strategy behind a single .env switch, with a measured benchmark instead of a guessed default
**Decision:** Added `RETRIEVAL_STRATEGY` to `.env` (`"vector"` | `"hybrid"` | `"reranked"`) and `retrieve_configured()` in `retriever.py` as the single dispatch entry point, now used by `spike_generate.py`/`spike_eval.py` instead of calling `retrieve()` directly. A single named switch (mirroring `GENERATION_PROVIDER`'s pattern) was chosen over independent per-feature boolean flags - the three strategies form a meaningful ladder (each one wraps the previous), and reranking without hybrid retrieval underneath isn't a combination the current design produces, so independent flags would add config surface without a real use case. Also added `src/retrieval/retrieval_benchmark.py`, which re-ingests the real corpus once and runs all three strategies against every question in `docs/eval-questions.md`, measuring both top-1 accuracy and average per-query latency (with an untimed warm-up call per strategy so one-time model-loading cost doesn't skew the numbers), writing a dated comparison report to `evals/retrieval_runs/`.
**Why:** Requested directly - the concern was that if each new retrieval feature (BM25 fusion, reranking) gets wired straight into the default code path, there is no way to measure afterward whether it was actually worth its added CPU cost, since the "before" behavior becomes unreachable once replaced. A config switch keeps every strategy runnable and comparable indefinitely, and the benchmark turns "reranking should be more accurate" from an assumption into a measured number, alongside its real latency cost - consistent with the project's root-cause-not-guess debugging philosophy applied to a design decision instead of a bug. `RETRIEVAL_STRATEGY` defaults to `"hybrid"` for now; the benchmark's actual output is what should decide whether `"reranked"` is worth defaulting to long-term.

---

### 2026-07-30 — Implement reranking for v1 instead of skipping it
**Decision:** Added `src/retrieval/reranker.py` using `sentence-transformers`' `CrossEncoder` (`cross-encoder/ms-marco-MiniLM-L-6-v2`) and `retrieve_reranked()` in `retriever.py`, which widens `hybrid_retrieve()`'s candidate pool and re-scores it with the cross-encoder for final ordering. This reverses the original `docs/learning-plan.md` framing for Concept 20 ("why we're skipping a paid reranker for v1").
**Why:** The original assumption was that reranking meant a paid API (e.g. Cohere Rerank), which doesn't fit the $0 budget. That assumption doesn't hold - `cross-encoder/ms-marco-MiniLM-L-6-v2` is free, runs locally via the same `sentence-transformers` library already a dependency (no new package), and is small enough for CPU, same profile as the embedding model. Since the actual constraint (free, local, CPU-only) is satisfied, there's no reason to skip a real second-stage precision step - it's the natural next layer on top of Concept 19's hybrid retrieval, not scope creep.

---

### 2026-07-30 — BM25 tokenizer must strip punctuation
**Decision:** `bm25_index.py`'s `_tokenize()` switched from `text.lower().split()` to `re.findall(r"[a-z0-9]+", text.lower())`.
**Why:** Found via a real failing test, not inspection - `test_hybrid_retrieve_returns_expected_doc_as_top_hit["What type of star is the Sun?"-"the-sun"]` returned `proxima-centauri` instead. Logging the actual candidate rankings (per `CLAUDE.md`'s "look at the actual retrieved chunks, not just the final answer") showed BM25 ranked `the-sun` third, behind `proxima-centauri` and `light-year`. Root cause: whitespace-only tokenization left the query's `"Sun?"` with its trailing `?` attached, so it never matched any document's `"sun."`/`"sun,"` token - the single most discriminating word in the question was silently dropped from BM25 scoring entirely, leaving generic overlapping words (`"star"`, `"the"`, `"is"`) to accidentally favor a different chunk. Stripping punctuation via regex fixed it. Secondary contributing factor, not fixed: `_RRF_K = 60` is tuned for realistic corpus sizes and is nearly rank-insensitive across only 5 candidates, so a corrupted BM25 ranking was enough to flip the fused winner on a razor-thin score gap - worth revisiting if `_RRF_K` should scale with corpus size once real content is added.

---

### 2026-07-30 — Hybrid retrieval via Reciprocal Rank Fusion (RRF), not weighted score blending
**Decision:** Added `src/retrieval/bm25_index.py` (BM25 lexical ranking via `rank-bm25`, rebuilt fresh from the Chroma collection on every call) and `hybrid_retrieve()` in `retriever.py`, fusing BM25 and vector-search rankings via RRF (`score = sum of 1/(60 + rank)` across whichever ranking(s) a chunk appears in). The original pure-vector `retrieve()` is left untouched, still used by `test_retrieval.py`; Concept 21 will run both against the full `docs/eval-questions.md` sweep to decide whether hybrid becomes the default for `spike_generate.py`/`spike_eval.py`.
**Why:** Cosine distance (bounded 0-2) and BM25 scores (unbounded, corpus-dependent) aren't on comparable scales, so directly blending raw scores would require normalization that's fiddly and would need re-tuning if the corpus changes. RRF only uses each method's rank position, not its raw score, so there's nothing to calibrate - a chunk that ranks well in either method (or both) rises to the top. Rebuilding the BM25 index fresh per call (rather than caching/persisting it) is an intentional simplicity tradeoff for a 5-document corpus; would need caching or a persisted index at real scale.

---

### 2026-07-30 — Scope-suppress chromadb's internal deprecation warnings in pytest
**Decision:** Added `filterwarnings = ["ignore::DeprecationWarning:chromadb"]` to `[tool.pytest.ini_options]` in `pyproject.toml`, rather than suppressing warnings project-wide.
**Why:** Running the new integration test on Python 3.14 surfaced ~113 `DeprecationWarning`s, all originating inside `chromadb==0.5.5`'s own dependencies — an `asyncio.iscoroutinefunction` compat shim in its OpenTelemetry code (deprecated in 3.14, slated for removal in 3.16) and a Pydantic v2.11 attribute-access pattern in `chromadb/types.py`. Neither is fixable in our own code since chromadb is pinned to 0.5.5 (for the earlier posthog telemetry fix). Scoping the ignore rule to `module: chromadb` keeps real warnings from our own code visible while silencing this specific, known, non-actionable noise. Worth revisiting if chromadb is ever upgraded, and definitely before Python 3.16 actually removes `asyncio.iscoroutinefunction` — if chromadb hasn't updated by then, this becomes a real break, not just a warning.

---

### 2026-07-27 — .env as the only source of truth for model/provider/timeout config
**Decision:** Removed all hardcoded fallback constants (`_FALLBACK_MODEL`, `_DEFAULT_MODEL`, `_DEFAULT_PROVIDER`, hardcoded `30`s timeout) from `gemini_client.py`, `groq_client.py`, and `llm_client.py`. Added `src/utils/env.py` (`require_env()`, `require_env_float()`) and `REQUEST_TIMEOUT_SECONDS` to `.env.example`. Missing config now raises a clear `RuntimeError` naming the missing variable, instead of silently falling back to a value that could disagree with `.env.example`.
**Why:** Requested directly — noticed code still hardcoded model/provider defaults after they'd already been moved to `.env`. The risk is real, not hypothetical: this session already hit two separate "code assumed a value that turned out wrong" bugs (Flash-Lite 404, the 20 req/day quota). A hardcoded fallback constant is a second source of truth for the same setting `.env.example` documents; the two *will* drift eventually. Failing loudly when config is missing is more annoying short-term than silently guessing, but it surfaces the problem immediately at the call site instead of as a confusing downstream error.

---

### 2026-07-27 — Pin httpx below 0.28; add 30s request timeouts to both LLM clients
**Decision:** Added `httpx<0.28` to dependencies. Also added an explicit 30-second request timeout to both `groq_client.py` (via `Groq(..., timeout=30.0)`) and `gemini_client.py` (via `request_options={"timeout": 30}` on `generate_content`).
**Why:** Groq client construction crashed with `TypeError: Client.__init__() got an unexpected keyword argument 'proxies'` — same shape as the earlier posthog bug: `groq==0.11.0` passes `proxies=` to `httpx.Client`, and httpx 0.28 removed that argument. `uv` had resolved a too-new httpx. Pinned the incompatible dependency rather than chasing the symptom, consistent with the posthog fix. Separately, a Gemini call appeared to hang with no response for an extended period — neither client had a timeout configured, so a slow/stuck request could block indefinitely with no feedback. A bounded timeout turns "stuck forever" into "fails after 30s," which is far less disruptive to the dev loop.

---

### 2026-07-27 — Upgrade Gemini fallback model to gemini-3.5-flash-lite
**Decision:** Gemini's model env var changed default to `gemini-3.5-flash-lite` (was `gemini-2.5-flash`), and was renamed from `GENERATION_MODEL` to `GEMINI_MODEL` — matching `GROQ_MODEL`'s naming, since each provider now has its own model-override variable (`GENERATION_PROVIDER` remains the top-level switch between them). Groq remains the default `GENERATION_PROVIDER` — this only changes what Gemini falls back to when explicitly selected.
**Why:** Account dashboard shows `gemini-3.5-flash-lite` at 500 requests/day, 15 RPM, 250K TPM — a real improvement over `gemini-2.5-flash`'s confirmed 20/day. Still well under Groq's 14,400/day, so it doesn't change the default provider choice, but it makes Gemini usable for more than rare spot-checks if ever needed (e.g. comparing answer quality between providers). Model string confirmed as `gemini-3.5-flash-lite` via Google's own docs before wiring it in, avoiding a repeat of the flash-lite-2.5 404 mistake.

---

### 2026-07-27 — Switch default generation provider from Gemini to Groq
**Decision:** `src/generation/llm_client.py` is now the entry point for generation, dispatching to a provider chosen by `GENERATION_PROVIDER` in `.env` (default: `groq`, model `llama-3.1-8b-instant`). Gemini (`gemini_client.py`) stays fully working but is no longer the default — reachable by setting `GENERATION_PROVIDER=gemini` for occasional spot-checks.
**Why:** Hit a real `429 ResourceExhausted` from Gemini during normal Track B testing. The error body is authoritative and says `quota_value: 20`, `GenerateRequestsPerDayPerProjectPerModel-FreeTier` for `gemini-2.5-flash` — the actual free-tier limit is **20 requests/day**, not the 250/day figure researched and logged in the entry below (blog research vs. a live API error; trust the error). At 20/day, Gemini can't support an iterative dev loop at all — `spike_eval.py` alone uses 6 calls, 30% of the daily budget in one run. Groq's `llama-3.1-8b-instant` free tier is 14,400 requests/day (30 RPM), which comfortably supports iteration. Third-party research on free-tier limits should be treated as a starting estimate, not ground truth — the actual quota only became known by hitting it.

---

### 2026-07-27 — Switch default Gemini model from Flash-Lite to Flash
**Decision:** Default `GENERATION_MODEL` is now `gemini-2.5-flash`, read from `.env` at call time instead of hardcoded in code. The earlier "Free-tier stack for v1" decision (2026-07-26) chose Flash-Lite specifically for its higher free-tier quota (15 RPM/1,000 req per day) — that reasoning is now superseded for new API keys.
**Why:** `gemini-2.5-flash-lite` returned `404 This model ... is no longer available to new users` when actually called — Google restricted it to existing users only sometime after the original decision was made. Flash is the working fallback, but has a lower free-tier quota (10 RPM/250 req per day per public docs at the time of the original decision) than what Flash-Lite offered, so quota discipline (Concept 5-era logging, caching repeated calls, not burning quota on routine test runs) matters more now than originally planned. Worth rechecking Google's current free-tier rate limits periodically — these change without notice, as already noted in the original roadmap research.

---

### 2026-07-27 — Standardize on Python `logging` over `print`
**Decision:** All scripts/modules use the `logging` module (`logger = logging.getLogger(__name__)` per module, `configure_logging()` from `src/utils/logging_config.py` called once per entry point) instead of bare `print()`, with `INFO`-level messages at each meaningful step of the data flow.
**Why:** Requested to make the actual code flow visible while learning — timestamped, leveled logs showing "what was loaded / computed / stored / retrieved and its key values" teach the pipeline's behavior far better than silent success or scattered prints. This also isn't throwaway spike scaffolding: Track F (observability) builds directly on this same convention, so adopting it now avoids a rewrite later.

---

### 2026-07-27 — Pin posthog below 3.0
**Decision:** Added an explicit `posthog<3.0.0` pin alongside `chromadb==0.5.5`.
**Why:** chromadb 0.5.5's bundled telemetry client calls `posthog.capture()` with the old (pre-3.0) positional signature. Without the pin, `uv` resolved the newest posthog (7.x), which broke that call and printed "Failed to send telemetry event" on every Chroma operation. Disabling telemetry via `ANONYMIZED_TELEMETRY=False` did not fully suppress it in this chromadb version — the client object still gets constructed before the setting is checked. Pinning posthog to a compatible major version fixed it at the source instead of just muting a symptom.

---

### 2026-07-26 — Free-tier stack for v1
**Decision:** Local sentence-transformers embeddings + Chroma (dev) → Qdrant Cloud free tier (hosted demo) for vectors; Google Gemini API free tier (Flash-Lite model) for generation, Groq as backup; RAGAS for eval; FastAPI + Render free tier for deployment.
**Why:** Dev laptop has no usable GPU (CPU-only for AI work), and the goal is to keep the whole project at $0/month. Flash-Lite specifically chosen over Flash/Pro because it has the highest free-tier rate limits (15 RPM / 1,000 req/day vs Pro's 5 RPM / 100/day), after an earlier project on Gemini Pro exhausted its quota in 3-5 questions.
