# Decisions Log

One entry per nontrivial architectural choice — what was decided and why. Keeps you from re-litigating the same decision months later.

**Newest entries go on top**, same as `docs/learning-log.md`.

## Format

### YYYY-MM-DD — Short title
**Decision:** what was chosen.
**Why:** the reasoning, alternatives considered, tradeoffs accepted.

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
