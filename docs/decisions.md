# Decisions Log

One entry per nontrivial architectural choice — what was decided and why. Keeps you from re-litigating the same decision months later.

**Newest entries go on top**, same as `docs/learning-log.md`.

## Format

### YYYY-MM-DD — Short title
**Decision:** what was chosen.
**Why:** the reasoning, alternatives considered, tradeoffs accepted.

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
