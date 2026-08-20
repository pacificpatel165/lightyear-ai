# Learning Plan — Concept by Concept

How we build LightYear AI: one concept at a time, never a full phase dumped in one shot. Every concept follows the same six-step loop before moving to the next:

1. **Learn** — short explanation of the concept, why it matters here, and the tradeoffs relevant to a $0/CPU-only setup. For concepts dense enough to benefit from a picture (RAG flow, chunking tradeoffs, hybrid search, RAGAS metrics), we produce a one-page visual summary in `docs/concepts/` — see `docs/concepts/README.md` for the format. Not every concept needs one.
2. **Design** — decide how *this project specifically* will implement it (options considered, choice made).
3. **Code** — implement just that piece, nothing ahead of it.
4. **Test** — write the test(s) for that piece and run them (Track S spike steps skip formal tests on purpose — see Track S note).
5. **Checkpoint** — log the decision in `docs/decisions.md` (if it was a real decision) and the session in `docs/learning-log.md`.
6. **Commit** — `git add` + `git commit` referencing the concept number (e.g. `git commit -m "Concept 4: minimal ingestion (spike)"`) before starting the next concept's Learn step. One concept = one commit; don't let two concepts' code land in the same commit.

Nothing gets built out of order. Retrieval isn't touched until ingestion works and is tested; generation isn't touched until retrieval is verified against `docs/eval-questions.md`. And nothing gets explained-and-coded in the same breath as a prior concept's commit — commit first, then move on.

---

## Track A — Foundations (concept only, no code yet)
1. What RAG is and why it beats fine-tuning/pure-LLM for this use case ✅
2. The layered architecture of this project (ingestion → retrieval → generation → features → api) and why the boundaries are drawn there

## Track S — End-to-end spike (build fast, deepen later)

Sequencing choice: **spike first, then deepen** (not fully depth-first). We build one crude, naive, end-to-end pass across ingestion → retrieval → generation before hardening any single layer. Goal is a working loop you can point at, fast — polish comes in Tracks B-D afterward, now that you have a mental model of where each concept fits.

3. What a spike is and why we're doing one here (speed over rigor, on purpose)
4. Code: minimal ingestion — a handful (~5) of sample astronomy snippets, fixed-size chunking, no cleaning polish
5. Code: embed chunks (`sentence-transformers`) and store in Chroma
6. Code: naive top-k cosine retrieval — no hybrid search, no reranking
7. Code: simple grounded prompt → Gemini Flash-Lite → printed answer with source
8. Manual check: run 3-5 questions from `docs/eval-questions.md` through the spike and eyeball the results — no formal test suite yet, that's intentional
9. Checkpoint: log what worked and what felt shaky in `docs/learning-log.md` — this becomes the punch list for Tracks B-D

## Track B — Deepen ingestion (Phase 1)
10. Document loading & cleaning (the real version, replacing the spike's shortcut)
11. Chunking strategies (fixed vs. semantic vs. hierarchical) → design the real chunking approach, replace the spike's naive fixed-size chunking
12. Test: unit tests for the chunker
13. Embeddings — what they are, why local `sentence-transformers` fits our CPU-only constraint
14. Vector stores — what Chroma actually does under the hood
15. Test: integration test — ingest the fixture corpus, assert chunk count/embedding dimensions
16. Checkpoint

## Track C — Deepen retrieval (Phase 2)
17. Similarity search / cosine similarity / top-k retrieval — the theory behind what the spike did blindly
18. Test: known query returns the expected chunk
19. Hybrid search — why vector-only search misses exact terms; BM25 fusion; replace the spike's naive retriever
20. Reranking — what it buys you, why we're skipping a paid reranker for v1
21. Test: run all of `docs/eval-questions.md` through retrieval, inspect actual retrieved chunks
22. Checkpoint

## Track D — Deepen generation (Phase 3)
23. Grounded prompting — instructing the model to answer only from context, cite sources, say "I don't know"; replace the spike's simple prompt
24. Test: mocked prompt-formatting test + a handful of live calls against eval questions
25. Multi-turn conversation / session memory
26. **Milestone checkpoint:** hardened ask → retrieve → generate → cited answer loop working end-to-end against all eval questions

## Track E — Educational features (Phase 4)
27. Structured-output prompting (getting reliable JSON back from an LLM)
28. Code + test: quiz generation
29. Flashcards & spaced repetition (SM-2 algorithm)
30. Code + test: flashcard extraction/scheduling
31. Simple recommendation logic (rule-based, not ML)
32. Code + test: recommendations
33. Checkpoint

## Track F — Productionization & deployment (Phase 5) — reopened 2026-08-05 (Concept 46)
34. API design basics — REST, FastAPI routing/schemas ✅
35. Code + test: FastAPI endpoints wrapping the pipeline ✅
36. Evaluation harness — what RAGAS actually measures (faithfulness, answer relevance, context precision) ✅
37. Code: eval script logging dated runs to `evals/ragas_runs/` ✅
38. Observability & guardrails — logging, rate limiting, input sanitization, cost tracking ✅
39. Code: add logging/guardrails ✅
40. Containerization — Docker basics, why it matters for reproducible deploys ✅
41. Code: Dockerfile ✅
42. Deployment — Render free tier, cold starts, what changes vs. local ✅
43. Deploy and verify the live demo ✅ — live at lightyear-ai.onrender.com (Suspend when not actively demoing, see docs/decisions.md)
44. (Optional) CI basics — GitHub Actions running `pytest` on push ✅
45. Final end-to-end check against the deployed API + retrospective in `docs/learning-log.md` ✅
46. Auth guardrail — the live deploy made Concept 34's "no auth for v1" call a real risk (public URL + personal API key), not a hypothetical one. HTTP Basic Auth added on every route except `/health`. ✅ — see `docs/decisions.md` for the full design rationale (why Basic Auth over an API key header, why a shared credential and not per-user accounts/OAuth).

---

## Track G — Local GUI (Phase 6, added 2026-08-05) ✅ complete 2026-08-05

User-initiated pivot after Track F: rather than investing further in permanent hosting for a $0 demo, build a lightweight, purely local GUI on top of the existing pipeline - specifically for generating astronomy quiz questions grounded in the real corpus (`data/raw/*.txt`, already the same source `generate_quiz_question()` uses). Framework: Streamlit, calling directly into existing `src/features`/`src/generation` functions - no need to route through the FastAPI layer for a single-user local tool, though that's worth revisiting if Track G ever grows a reason to.

Rough shape (renumbered to 47-51 after Track F's Concept 46 addition):
47. Streamlit basics — what it is, why it fits "lightweight local GUI" better than Gradio, a custom HTML/JS frontend, or a desktop toolkit; session state / rerun model ✅
48. Design: password gate (reuses ADMIN_USERNAME/ADMIN_PASSWORD) → sidebar app shell (Quiz, Flashcards, Review, Recommendations, Stats) with a persistent health-status dot. Calls the FastAPI app over HTTP with Basic Auth (not direct src/ function calls) — a deliberate clean-architecture-over-performance choice, since this isn't a commercial tool. See docs/decisions.md. ✅
49. Code: minimal working Streamlit app wired to the running API (`GET /health`, `POST /quiz` first) ✅ — `src/gui/api_client.py` + `src/gui/streamlit_app.py`, all five views (Quiz, Flashcards, Review, Recommendations, Stats)
50. Test: whatever is realistically testable here (Streamlit apps are UI-heavy - likely light coverage, mocked `requests` calls for any pure logic pulled out of the app) ✅ — `tests/test_gui_api_client.py` covers `src/gui/api_client.py` fully; `streamlit_app.py` deliberately omitted from coverage (see docs/decisions.md)
51. Polish/checkpoint — informed by actually using it once built, same "learn from a live run" pattern used throughout this project ✅ — chroma_db moved under data/, dead folders removed, run_local.py added, Track H sketched

---

## Track H — Richer ingestion sources (started 2026-08-18) ✅ complete 2026-08-19

52. Learn: PDF/HTML extraction challenges (column layouts/headers/footers corrupting naive PDF text extraction; scraped HTML being mostly boilerplate, not content) ✅
53. Design: `data/raw/` (original, unmodified, gitignored) vs `data/processed/` (clean, uniform, committed - the real corpus) split; offline conversion scripts over teaching `loader.py` new formats; `pypdf` for PDF, `trafilatura` for web, both in a new `ingest` extra kept out of core/Docker ✅ — see `docs/decisions.md`
54. Code + Test: migrate the data layout (5 existing files moved, `loader.py`/`build_index.py` updated) and build `src/ingestion/convert_pdf.py` + `convert_web.py`, each with unit tests mocking the pypdf/trafilatura boundary ✅ — `tests/test_convert_pdf.py`, `tests/test_convert_web.py`
55. Source and add 3-5 real NASA/ESA documents (mix of PDF and HTML, per the agreed small-first-pass scope), log each in `data/licenses.md`, run the converters for real, rebuild the index, verify via `retrieval_benchmark.py` ✅ — grew beyond the original 3-5 scope to 10 real user-sourced documents (2 PDF, 8 HTML) once real downloads were available; final 15-doc corpus verified via `retrieval_benchmark.py` (100% on reranked, 92% on vector/hybrid — one real, explained corpus-imbalance failure, not a bug, see `docs/decisions.md`)
56. Grow `docs/eval-questions.md` alongside the bigger corpus - not after it, same rule as everywhere else in this project ✅ — grew to 14 questions across two passes; also caught and fixed a stale out-of-scope question (Andromeda's distance became answerable once `galaxies-hubble-focus.pdf` was added)
57. Once the corpus is meaningfully bigger: revisit chunking/retrieval decisions made against a ~5-document corpus (Concept 11/19/20) - hybrid search and reranking tradeoffs found at spike scale may not hold at real scale ✅ — diagnosed a real vector/hybrid failure (Milky Way rotation question) with two targeted tests before writing any fix code; both confirmed no retrieval-side algorithm change could fix it (the correct chunk was competitive, not crowded out), so the retrieval-side fix was dropped in favor of a corpus-side one: retired the 306-chunk `galaxies-hubble-focus.pdf` that caused the imbalance, replaced it with smaller real topic-scoped sources, and built folder-based `data/raw/` organization (`doc_id_from_path()`) so multiple real docs per topic stay manageable going forward — see `docs/decisions.md` for the full reasoning and the two real bugs (double-prefixed folder+filename, a wrong URL guess) caught while applying it
58. Checkpoint ✅ — see `docs/learning-log.md`'s Track H retrospective entry; corpus is now 16 real documents, no Track I defined yet

---

## Interstitial (between Track H and whatever's next)

59. Groq model swap: `llama-3.1-8b-instant` → `openai/gpt-oss-20b` (stronger model, real 14x drop in free-tier daily headroom - 1,000 req/day vs 14,400 - verified against Groq's own rate-limits docs, not a blog estimate) ✅ — see `docs/decisions.md`. Small config/doc-cleanup task, not a full Learn→Design→Code→Test arc, so kept out of a formal track.

---

## Track I — Gradio GUI (Phase 8, started 2026-08-20) ✅ complete 2026-08-20

A second local GUI alongside Streamlit (Track G), not a replacement — user-requested after finding Streamlit's flow limiting for a "normal user." Planned in stages with explicit user confirmation at each: track shape, then a multi-user-accounts idea (proposed, then deliberately dropped in favor of staying single-credential, consistent with Concept 46), then the concrete page design. Same architecture as Track G: a real HTTP client of the FastAPI app via `src/gui/api_client.py`, single shared admin credential, designed for public sharing (`share=True`/Hugging Face Spaces) from the start.

60. Learn: Gradio's `Blocks` API vs `Interface`, event/callback model, `gr.State`, sharing paths ✅
61. Design: one-page `Blocks` layout (login gate → `gr.Tabs()` per route), CSS/background styling, reuse of `api_client.py` ✅ — see `docs/decisions.md`
62. Code: `api_client.ask_question()` + minimal skeleton (login gate + `/health` + `/ask` chat tab) ✅
63. Code: remaining tabs — Quiz, Flashcards (create/due/review), Recommendations, Stats ✅ — `src/gui/gradio_app.py`, all callbacks as plain testable functions decoupled from Blocks wiring
64. Test: `tests/test_gradio_app.py` — full coverage of the callback layer via mocked `api_client` calls; `build_app()`'s Blocks wiring itself left to manual verification, same convention as `streamlit_app.py` ✅
65. Public sharing: `GRADIO_SHARE` env var (optional, default false) gating `launch(share=True)` for a temporary tunnel ✅ — see `docs/decisions.md`; Hugging Face Spaces documented as the permanent-hosting follow-up in README, not implemented. **Confirmed live 2026-08-20**: a real `*.gradio.live` URL loaded the login screen (CSS background, form) correctly over the public tunnel; the "Could not reach the API" error path also fired correctly when the API wasn't running yet, confirming `_base_url()`'s lazy read and `do_login()`'s error handling both work over a public URL, not just localhost.
66. Checkpoint: `docs/decisions.md`, `docs/learning-log.md`, `run_local.py --gradio` option ✅ (added in Concept 63), README update, plus a full-repo `ruff check` cleanup (23 auto-fixed, 13 line-length fixed by hand) and one third-party warning suppressed (`starlette`'s `python-multipart` import warning) - all confirmed by a real `uv run pytest` (204 passed) ✅

---

## Ground rules

- We don't start a new numbered item until the current one has working, tested code (where applicable) and a checkpoint entry.
- Every retrieval/generation change gets checked against `docs/eval-questions.md`, not eyeballed.
- If a concept has real depth (e.g., embeddings, hybrid search), the "Learn" step can point to specific docs/papers to read outside the session — Cowork/Claude Code will explain the core idea, but reading primary sources is part of actually learning this.

## This is a simulation of real practice, not a production build

The point is to mimic how a real RAG project gets architected, designed, coded, and tested — not to reach production-grade confidence. That changes how we spend effort:

- **Explanations default to concise**, not exhaustive. Deep dives happen only when a concept genuinely warrants it (embeddings math, hybrid search, RAGAS metrics) or when explicitly requested — not as the default mode.
- **Claude effort level: default to Medium** for explanations, routine coding, and boilerplate. Reserve High effort for the moments that actually need it — a stubborn retrieval bug, a real design tradeoff with no obvious answer. Quality-per-token matters more here than squeezing out the last bit of polish.
- **Testing favors mocks over live calls.** Unit and integration tests mock the LLM by default (per `CLAUDE.md`); live Gemini/Groq calls are for spot-checking against `docs/eval-questions.md`, not for routine test runs — this keeps both Claude usage and free-tier API quota from burning on repetition.
- **Skip production hardening that has no learning payoff here.** E.g., we'll still add basic guardrails/logging in Track F because *understanding* observability is part of the curriculum, but we won't chase things like high-availability, horizontal scaling, or enterprise auth — those aren't what this project is teaching.
