# Learning Log

Dated notes: what you learned, what confused you, what you'd do differently. Write an entry every session — it's more useful in three months than it feels right now.

**Newest entries go on top** — add new entries directly below "Format", above the most recent existing entry, so the file reads latest-first.

## Format

### YYYY-MM-DD
**Did:** what you worked on.
**Learned:** the actual concept/skill gained.
**Confused by / open question:** anything unresolved.
**Next:** what you'll tackle next session.

---

### 2026-07-30 — Track C, Concept 19: hybrid search (BM25 + vector, fused via RRF)
**Did:** Built `src/retrieval/bm25_index.py` (BM25 lexical ranking over the Chroma collection's chunks, via `rank-bm25`) and `hybrid_retrieve()` in `retriever.py`, fusing it with the existing vector search via Reciprocal Rank Fusion (RRF chosen over weighted score blending since cosine distance and BM25 scores live on incompatible scales - RRF only needs rank order, nothing to calibrate). Original `retrieve()` untouched. Shared the ingestion fixture into `tests/conftest.py` and added `tests/test_hybrid_retriever.py` (BM25-only unit tests plus a 5-question regression sweep). Hit a real failing test - `hybrid_retrieve` returned `proxima-centauri` instead of `the-sun` for "What type of star is the Sun?" - and root-caused it properly (logged the actual candidate rankings rather than guessing): naive whitespace tokenization left the query's `"Sun?"` unmatched against any document's `"sun."`, silently dropping the most important query word from BM25 scoring; fixed via regex-based punctuation-stripping tokenization. Both decisions logged.
**Learned:** Two things stacked to cause the bug, and only one needed fixing. The tokenizer was the real root cause (fixed). But it also exposed that `_RRF_K = 60` - a constant from the RRF literature tuned for realistic corpus sizes (hundreds-thousands of candidates) - is nearly rank-insensitive across only 5 candidates: `1/61` vs `1/63` is a razor-thin gap, so a single corrupted ranking was enough to flip the fused winner. Left as a noted, not-yet-fixed tradeoff since fixing the tokenizer resolved the actual test failure - worth watching if it resurfaces as the corpus grows. Also walked through the two-loop RRF accumulation in `hybrid_retrieve()`: `dict.get(chunk_id, 0.0)` is what lets a chunk appearing in both the vector and BM25 rankings accumulate both contributions (loop two adds onto whatever loop one already stored), while a chunk appearing in only one ranking just gets that one contribution, no special-casing required. Learned that a cross-encoder reranker (e.g. `cross-encoder/ms-marco-MiniLM-L-6-v2`) is free/local, not a paid API, and isn't a BM25 alternative - it's a second-stage precision re-scorer that jointly encodes query+candidate together, only run on the small candidate set hybrid retrieval already narrowed down. Directly previews Concept 20 and means `docs/learning-plan.md`'s current "skipping a paid reranker for v1" framing is worth revisiting there.
**Confused by / open question:** whether `_RRF_K` should scale down for this project's tiny corpus - deferred, not blocking.
**Next:** Track C, Concept 20 — reranking: what it buys you, and reconsidering whether a free local cross-encoder changes the "skip reranking for v1" plan.

---

### 2026-07-30 — Track C, Concept 18: test that a known query retrieves the expected chunk
**Did:** Wrote `tests/test_retrieval.py` — formalizes `docs/eval-questions.md` for the retrieval layer alone (no LLM call, no generation cost). 6 tests: 5 parametrized cases running each known astronomy question through the real `retriever.retrieve()` and asserting the correct source document comes back as the top hit, plus one test confirming hits are sorted by ascending distance. Uses a module-scoped fixture that ingests the real fixture corpus once and reuses it across all 5 questions (re-embedding per question would be needlessly slow), isolated from the real `chroma_db/` via manual save/restore of `vector_store`'s DB path/collection name in a try/finally, since pytest's `monkeypatch` fixture is function-scoped only and can't be used at module scope. All 6 passed (25.55s, dominated by real embedding calls).
**Learned:** `@pytest.mark.parametrize("name1,name2", LIST_OF_TUPLES)` unpacks each tuple positionally into the named parameters, running the test once per tuple — pytest auto-generates a readable test ID per case from the parameter values (e.g. `test_...[How far is Proxima Centauri...-proxima-centauri]`), so a single failing case is immediately identifiable instead of one test covering all 5 silently. Also: `print()` inside a test is captured and hidden by default unless the test fails or you pass `-s`; since `retriever.py` already logs distances properly via `logging` (not `print`), the better way to see them during a passing run is `--log-cli-level=INFO` rather than adding throwaway prints.
**Confused by / open question:** none.
**Next:** Track C, Concept 19 — hybrid search: why vector-only search misses exact terms, BM25 fusion, replacing the spike's naive retriever.

---

### 2026-07-30 — Track C, Concept 17: similarity search / top-k retrieval theory
**Did:** Learn-only concept, no new code — formalized what `retriever.py` (built in the Track S spike) has been doing all along: embed the query, ask Chroma's HNSW index for the `top_k` closest chunks by cosine distance, rather than brute-force scanning. Confirmed the design choice of `k=3` as a deliberate tradeoff (too small risks missing a fact split across neighboring chunks; too large dilutes the grounded prompt and costs more tokens), not an arbitrary default.
**Learned:** Cosine *distance* (what Chroma reports, via `hnsw:space="cosine"`) and cosine *similarity* (what this session's hand-computed dot-product walkthroughs produced) are simply inverses: `cosine_distance = 1 - cosine_similarity`. Distance 0.0 means identical direction/meaning (similarity 1.0); distance grows as vectors diverge. Easy to misread if you assume "distance" behaves like "similarity" (bigger = better) - it's the opposite.
**Confused by / open question:** none.
**Next:** Track C, Concept 18 — test: verify a known query returns the expected chunk, turning this concept's theory into something checked automatically rather than eyeballed.

---

### 2026-07-30 — Track B checkpoint (Concept 16): ingestion deepened, Track B closed
**Did:** Closed out Track B. Starting point was the Track S spike's shortcuts (5 hardcoded snippets in Python, fixed-size chunking that cut mid-word, zero test coverage) — all replaced: `loader.py` reads and cleans real `data/raw/*.txt` files (Concept 10); `chunker.py` does sentence-boundary-aware chunking with overlap, replacing the naive fixed-size cuts (Concept 11); `tests/test_chunker.py` added the project's first real pytest suite, 13 unit tests covering sentence-splitting edge cases, budget respect, overlap correctness, and never cutting mid-sentence (Concept 12); embeddings (Concept 13) and Chroma/HNSW (Concept 14) got proper theory passes explaining what the spike's `embedder.py`/`vector_store.py` were actually doing under the hood, not just how to call them; and `tests/test_ingestion_pipeline_integration.py` verified the real chain end-to-end — load, chunk, embed, store, retrieve-by-similarity — against an isolated vector store (Concept 15). Along the way, also picked up two general testing tools worth remembering: `monkeypatch` for safe attribute/env substitution with auto-revert, and `unittest.mock` for asserting how a dependency was called — different jobs, often combined.
**Learned (the honest state of ingestion now, Track-S-checkpoint style):** Ingestion is meaningfully hardened compared to the spike — real files, real chunking with a documented tradeoff (sentence-aware over semantic/hierarchical, since the corpus is small), and two levels of test coverage (unit + integration). What's still spike-shaped and intentionally deferred to later tracks: retrieval is still pure vector similarity with no hybrid/BM25 and no reranking (Track C's whole job); the embedding model choice was justified but never benchmarked against alternatives (out of scope — not the point of a $0/CPU learning project); and the corpus is still just 5 small original documents, not real sourced astronomy content (a scale question for whenever the project moves past the learning phase).
**Confused by / open question:** none — the remaining gaps are expected Track C/D territory, not surprises.
**Next:** Track C, Concept 17 — similarity search / cosine similarity / top-k retrieval, the formal theory behind what the spike (and this session's own dot-product walkthroughs) already did in practice.

---

### 2026-07-30 — Track B, Concept 15: integration test for the real ingestion pipeline
**Did:** Wrote `tests/test_ingestion_pipeline_integration.py` — the first test that spans multiple modules together rather than one function in isolation: `load_documents()` -> `chunk_documents()` -> `embed_texts()` -> Chroma add/count, run against the real `data/raw` fixture corpus. Unlike `test_chunker.py`, this deliberately calls the real local embedding model for real (no mocking — it's free/local CPU work, not a quota-burning LLM call, consistent with `CLAUDE.md`'s "mock LLM calls" convention rather than "mock everything"). The vector store side is isolated via `monkeypatch` + pytest's `tmp_path` fixture, redirecting `vector_store._DB_PATH`/`_COLLECTION_NAME` to a throwaway location so the test never touches the real `chroma_db/`. All 3 tests passed on a clean run (13s, dominated by the real embedding calls). Also hit and fixed a batch of `DeprecationWarning`s from `chromadb==0.5.5`'s internals (an `asyncio.iscoroutinefunction` compat shim, a Pydantic v2.11 attribute-access pattern) surfacing only because of the local Python 3.14 + Pydantic 2.11 combo — not fixable in our own code, so scoped-suppressed via a `filterwarnings` rule in `pyproject.toml` targeting only warnings sourced from `chromadb`, logged as a real decision in `docs/decisions.md`.
**Learned:** `monkeypatch` (pytest-native) and `unittest.mock` solve different problems and aren't really competing tools. `monkeypatch` substitutes a value (an attribute, env var, dict entry) for the duration of a test with guaranteed auto-revert — right fit when the question is "did the code pick up a different value," which is exactly what redirecting `_DB_PATH` needed. `unittest.mock`'s `Mock`/`patch` additionally *records* how something was called (call count, arguments) and lets you force return values or exceptions — the right fit when the question is "did my code call this dependency correctly," which is what Track D's future LLM-mocking tests will need (assert `llm_client.generate()` was called once with the expected grounded prompt, without hitting Groq/Gemini for real). The two are often combined in practice, not mutually exclusive.
**Confused by / open question:** none.
**Next:** Track B, Concept 16 — checkpoint to close out Track B, then hand off to Track C (deepen retrieval: similarity search theory, hybrid search/BM25, reranking).

---

### 2026-07-30 — Track B, Concept 14: vector stores (Chroma / HNSW) deep-dive
**Did:** Learn-only concept, no new code — deepened understanding of what `vector_store.py` (built in the Track S spike) is actually doing under the hood. Covered: Chroma as an embedded, file-persisted vector database (`PersistentClient(path="chroma_db")`) rather than a separate server; and how it makes nearest-neighbor search fast via an HNSW (Hierarchical Navigable Small World) index instead of brute-force comparing a query against every stored vector.
**Learned:** HNSW is best understood as a skip list built on top of a graph. A BST gets O(log n) search by exploiting strict ordering (less-than/greater-than); vectors have no such ordering, only "closer to"/"farther from," so HNSW fakes a similar effect with randomly-assigned layers (most vectors only in the sparse bottom layer, fewer in each sparser layer above, same decaying-probability trick a skip list uses) plus greedy graph traversal — each node only connects to a handful of its own nearest neighbors (the "small world" property), so search starts at a sparse top-layer entry point, greedily walks toward the query, and drops a layer each time no closer neighbor is found, narrowing the search the way a BST narrows a range. The real difference from a BST: HNSW is an *approximate* nearest-neighbor search (overwhelmingly likely correct, not guaranteed), trading exactness for roughly O(log n) speed instead of O(n) brute force. Also clarified "sparse" as a general term (few actual elements vs. total possible — sparse matrices only store non-zero values; a DB's sparse index holds one entry per data block rather than per row, relying on sorted data plus a within-block scan) — HNSW's top layers are "sparse" in exactly that sense: a small subset of vectors used as long-range waypoints, versus the dense bottom layer holding everything, same tradeoff as a DB using a sparse index to jump to the right block before scanning it row-by-row.
**Confused by / open question:** none.
**Next:** Track B, Concept 15 — integration test: ingest the fixture corpus through the real `loader.py` + `chunker.py` + `embedder.py` + `vector_store.py`, assert chunk count/embedding dimensions.

---

### 2026-07-30 — Track B, Concept 13: embeddings deep-dive
**Did:** Learn-only concept, no new code — deepened understanding of what `embedder.py` (built back in the Track S spike) is actually doing. Covered: how `sentence-transformers` (all-MiniLM-L6-v2) turns text into a 384-dim vector via a small transformer + mean pooling over token vectors; where the "meaning" comes from (pretrained on 1B+ sentence pairs with a contrastive objective — pull similar pairs together, push dissimilar ones apart — not trained on this project's astronomy text at all); and why this specific model fits the $0/CPU-only constraint (small, fast on CPU, no per-call API cost, good enough for a 5-document corpus even though a bigger/paid model would edge it out on raw quality).
**Learned:** Sentence embeddings are a different technique from older word embeddings (word2vec/GloVe), which output one fixed vector per individual word. `sentence-transformers` embeds a whole sequence at once — in this project, a whole ~400-char chunk of several sentences, never a single word — so surrounding context disambiguates meaning (e.g. "Mars" alone is ambiguous, "Mars is the fourth planet from the Sun" isn't) before it collapses into one vector via mean pooling. This maps directly to existing code: `chunk_documents()` groups multiple whole sentences per chunk, and `embed_texts()` is called on each entire chunk string, never per-word.
**Confused by / open question:** none.
**Next:** Track B, Concept 14 — vector stores: what Chroma is actually doing under the hood with these vectors.

---

### 2026-07-30 — Track B, Concept 12: unit tests for the chunker
**Did:** Wrote `tests/test_chunker.py` — the first real pytest suite in the project (13 tests), covering `split_sentences` (basic splitting, empty input, no terminal punctuation, `?`/`!` handling), `chunk_text` (never cuts mid-sentence, respects the char budget, overlap correctly repeats the last sentence into the next chunk, no duplication when overlap is off, an oversized single sentence still comes back whole rather than being cut), and `chunk_documents` (doc_id/chunk_id wiring, sequential chunk ids across a long document). All 13 passed on the first real run.
**Learned:** `uv sync` only installs the main `dependencies` list, not `[project.optional-dependencies]` extras — `pytest` is under the `dev` extra, so it wasn't actually installed yet even though it's in `pyproject.toml`. Needed `uv sync --extra dev` to pull it in. Also reinforced a testing habit: for a boundary-heavy function like the chunker, property-based assertions (e.g. "every sentence in every chunk existed in the original text," "the last sentence of chunk N equals the first sentence of chunk N+1") catch more real bugs than hardcoding one exact expected output list, since they hold regardless of the precise character math.
**Confused by / open question:** none — clean run, no surprises in the chunker's actual behavior.
**Next:** Track B, Concept 13 — embeddings deep-dive: what they are, why local `sentence-transformers` fits the CPU-only/$0 constraint.

---

### 2026-07-27 — Track B, Concept 11: real chunking + a full generation-stack incident chain
**Did:** Designed and built the real chunker (`src/ingestion/chunker.py`): sentence-boundary-aware, ~400-char target, 1-sentence overlap, replacing the spike's mid-word fixed-size cuts — decision logged, tradeoff against semantic/hierarchical chunking explained. Verified via `spike_eval.py` (still 6/6 passing after the chunker swap). Along the way, hit and fixed a real chain of production-shaped problems: Groq client crashed on init (`proxies` kwarg removed in httpx 0.28+, same shape as the earlier posthog bug — pinned `httpx<0.28`); a Gemini call hung with no feedback (added 30s timeouts to both LLM clients); then, per feedback, removed every hardcoded model/provider/timeout fallback from the generation code (`gemini_client.py`, `groq_client.py`, `llm_client.py`) in favor of `src/utils/env.py`'s `require_env()`/`require_env_float()`, so `.env` is now the only source of truth and missing config fails loudly instead of silently drifting from `.env.example`. Also added provider/model labeling to `spike_eval.py`'s output (header + filename) so Groq and Gemini runs are easy to compare side by side.
**Learned:** Config drift is a real, recurring bug class, not a one-off — this session hit it twice (Flash-Lite 404, 20 req/day quota) before the fix (hardcoded fallback constants duplicating `.env.example`'s defaults) was actually addressed at the root. The general lesson: any value that can change outside your control (a model name, a rate limit, a deprecation) shouldn't have a second home in code — one source of truth, fail loudly if it's missing.
**Confused by / open question:** none — all fixes verified: Groq works post-httpx-pin, Gemini 3.5 Flash-Lite is wired up with a real (dashboard-confirmed) 500 req/day, and the eval report now shows which provider/model produced each run.
**Next:** Track B, Concept 12 — unit tests for the chunker (finally the real pytest suite starts, not just spike-eval convenience tooling).

---

### 2026-07-27 — Track B, Concept 10: real document loading & cleaning
**Did:** Moved the 5 spike snippets out of hardcoded Python (`sample_data.py`) into real files (`data/raw/*.txt`), and wrote `src/ingestion/loader.py` — reads all `.txt` files in `data/raw/`, cleans whitespace/line-endings, returns `{"id", "text", "source_path"}` per doc. Ran it: 5 files loaded and cleaned correctly.
**Learned:** Caught a `.gitignore` mistake from the original scaffold — it blanket-ignored everything under `data/raw/`, which is right for large scraped datasets but wrong here, since these 5 small original `.txt` files are fixtures the whole pipeline depends on and need to be committed. Fixed to ignore `data/raw/*` except `.txt` files specifically. Also logged the files in `data/licenses.md` as original content (not copied from anywhere), setting the pattern for when real sourced content (Wikipedia, NASA) gets added later.
**Confused by / open question:** none — clean run.
**Next:** Track B, Concept 11 — real chunking strategy, replacing the spike's fixed-size chunker that cuts mid-word.

---

### 2026-07-27 — Track S checkpoint (Concept 9): spike complete
**Did:** Closed out the spike. Full architecture from Concept 2 is real and working end to end — ingestion → chunk → embed → store → retrieve → generate → cited answer — verified against all 6 eval questions (5/5 correct + 1/1 correct decline). Track S is done: Concepts 3-9 all learned, designed, coded, checked, logged, and committed.
**Learned (the honest punch list for Track B onward, derived from what actually happened, not guessed in advance):** Chunking is fixed-size and cuts mid-word — no real chunking-strategy decision was made yet (Track B, Concept 11). Retrieval is pure vector similarity with no hybrid search, never stress-tested past 5 hand-picked snippets (Track C, Concepts 17-21). Generation's citation format isn't validated — nothing checks the cited chunk id is real, no multi-turn memory (Track D, Concepts 23-26). And there is no formal automated test coverage anywhere yet — `spike_eval.py` is convenience tooling, not a safety net; a regression tomorrow wouldn't be caught automatically.
**Confused by / open question:** none — the gaps above are expected, not bugs, and are exactly Track B/C/D's job to close.
**Next:** Track B, Concept 10 — document loading & cleaning, the real version, replacing the spike's 5 hardcoded snippets.

---

### 2026-07-27 — Track S, Concept 8: manual check (spike)
**Did:** Filled `docs/eval-questions.md` with real content for the first time — 5 in-scope questions (one per sample doc) plus 1 out-of-scope question to test decline behavior. Ran all 6 through the full spike loop. Result: 6/6 passed — every in-scope question retrieved the correct chunk and answered with the right fact and citation; the out-of-scope question (Andromeda galaxy distance) correctly declined with "I don't know" instead of answering from the model's own training knowledge. Also built `src/generation/spike_eval.py`, a batch runner so re-checking all 6 questions is one command instead of six, with a pass/fail check per question and a dated results file written to `evals/ragas_runs/` (gitignored, local run history).
**Learned:** The out-of-scope check is the one that actually proves grounding works — any model easily answers the Andromeda question correctly from memory, so watching it decline instead (because the prompt scopes it to context-only) is stronger evidence than the 5 correct answers combined. Also: batch-testing tooling doesn't have to wait for the "real" pytest suite (Track B/C/D) to be useful — a lightweight script over the same questions removes the repetitive-command friction now, without pretending it's real test coverage for code that's about to be replaced.
**Confused by / open question:** none — clean run.
**Next:** Track S, Concept 9 — the Track S checkpoint: log what worked and what felt shaky as the actual punch list for Track B (deepen ingestion).

---

### 2026-07-27 — Track S, Concept 7: grounded prompt → Gemini → cited answer (spike)
**Did:** Wrote `src/generation/prompt.py` (grounded prompt template demanding chunk-id citations and an explicit "I don't know" instead of guessing) and `src/generation/gemini_client.py` (minimal Gemini wrapper), tied together in `src/generation/spike_generate.py`. Ran it end-to-end: retrieval → prompt → Gemini → correctly cited answer (`"...4.24 light-years away [proxima-centauri-0]"`).
**Learned:** Three real-world things beyond the RAG concept itself. (1) `gemini-2.5-flash-lite` returned a 404 — no longer available to new API keys — so switched the default to `gemini-2.5-flash`, made the model name config-driven (`GENERATION_MODEL` in `.env`) instead of hardcoded, and logged the change in `docs/decisions.md` since it revises the earlier free-tier stack decision (lower quota headroom now: ~250 req/day vs. Flash-Lite's ~1,000). (2) Answer wording varies between identical calls — expected LLM sampling behavior (`temperature`), not a bug; what matters is the fact and citation staying consistent, which they did. (3) Caught a real security near-miss: a live API key briefly landed in `.env.example` (the committed template) instead of `.env` (gitignored) — confirmed it was never actually committed, fixed the file, and this is a good general lesson to always double check which of the two files you're editing.
**Also did:** Added a `SKIP_LLM_CALLS` env toggle to `src/generation/gemini_client.py` so chunking/embedding/retrieval iteration never has to spend Gemini free-tier quota — returns a clearly-labeled stub instead of calling the API. Documented as a standing convention in `CLAUDE.md`.
**Confused by / open question:** none — verified both the toggle (skips cleanly) and normal generation (unaffected).
**Next:** Track S, Concept 8 — manual check: run a handful of real questions through the full spike loop and eyeball the results (no formal test suite yet, by design). Then Concept 9, the Track S checkpoint, before moving into Track B.

---

### 2026-07-27 — Track S, Concept 6: naive top-k cosine retrieval (spike)
**Did:** Wrote `src/retrieval/retriever.py` (embeds a query, asks Chroma for the top-k closest chunks, returns chunk id/doc id/text/distance) and `src/retrieval/spike_query.py` as a runnable entry point. Also introduced real logging: `src/utils/logging_config.py` as a shared setup, switched `chunker.py`, `spike_ingest.py`, `embedder.py`, `vector_store.py`, and `spike_index.py` from `print()` to `logging` with `INFO`-level messages at each step, per request to see real code flow and values instead of just final output.
**Learned:** Structured logging turns "it ran" into "here's exactly what happened" — seeing the embedding dimension, chunk counts, and each hit's cosine distance logged in sequence makes the retrieval step's behavior legible in a way a single print of the final answer never would. Also formalized this as a standing convention (`docs/decisions.md`), not one-off spike scaffolding, since Track F (observability) builds on the same pattern later.
**Confused by / open question:** none — verified. "How far is Proxima Centauri from Earth?" returned `proxima-centauri-0` at distance 0.3737 vs. 0.4580/0.5929 for the next best; "What causes the phases of the Moon?" (worded very differently from the source text) returned `moon-phases-0` at 0.3205 vs. 0.7087 for the next best. Clean separation both times — the embedding model is matching on meaning, not just keyword overlap. Also noticed: the model reloads on every separate `uv run` invocation (each is a fresh process) — expected for a script, but the reason a real API process (Track F) loads it once and stays warm instead.
**Next:** Track S, Concept 7 — simple grounded prompt to Gemini Flash-Lite, producing a cited answer from the retrieved chunks.

---

### 2026-07-27 — Track S, Concept 5: embed + store in Chroma (spike)
**Did:** Wrote `src/retrieval/embedder.py` (local `sentence-transformers` wrapper, `all-MiniLM-L6-v2`), `src/retrieval/vector_store.py` (persistent Chroma collection wrapper, cosine similarity), and `src/retrieval/spike_index.py` tying chunking → embedding → storage together. Ran it: embedded and stored all 10 chunks successfully.
**Learned:** Hit a real dependency bug, not a code bug — chromadb 0.5.5's telemetry code calls `posthog.capture()` with an old positional signature that posthog>=3.0 removed, so `uv`'s default resolution (posthog 7.x) broke it on every Chroma call. Disabling telemetry via `ANONYMIZED_TELEMETRY=False` didn't fully suppress it in this chromadb version — the client is constructed before the setting is checked. Fixed by pinning `posthog<3.0.0` (logged in `docs/decisions.md`), not by muting the symptom. Also learned `uv sync` alone doesn't put `.venv` on `PATH` — use `uv run python ...` or activate the venv explicitly, otherwise plain `python3` silently falls back to system Python with none of the project's dependencies installed.
**Confused by / open question:** none now — root-caused and fixed rather than papered over.
**Next:** Track S, Concept 6 — naive top-k cosine retrieval: query the stored collection with a question and get back the closest chunks.

---

### 2026-07-27 — Track S, Concept 4: minimal ingestion (spike)
**Did:** Wrote the naive spike ingestion pieces — `src/ingestion/sample_data.py` (5 hardcoded astronomy snippets), `src/ingestion/chunker.py` (fixed-size 200-char chunking, no overlap, no sentence-boundary awareness), and `src/ingestion/spike_ingest.py` as a runnable entry point. Ran it: 5 docs → 10 chunks, confirmed some chunks cut mid-word as expected for character-based chunking.
**Learned:** Also formalized the learning workflow itself — added a sixth step (Commit) to the concept loop in `docs/learning-plan.md`, so each concept lands as its own git commit instead of accumulating uncommitted across concepts.
**Confused by / open question:** none — ran clean on first try.
**Next:** Track S, Concept 5 — embed the chunks locally and store them in Chroma.

---

### 2026-07-27 — Track A checkpoint
**Did:** Learned Concept 1 (what RAG is and why it beats fine-tuning/plain-LLM for this project) and Concept 2 (the layered architecture: ingestion → retrieval → generation → features → api). Made a one-page visual summary of Concept 1 (`docs/concepts/01-rag-basics.html`) and set up a reusable template for future concept docs. Decided on "spike, then deepen" sequencing instead of full depth-first per track.
**Learned:** RAG answer quality is bounded by retrieval quality, not generation quality — this is *why* the project builds/tests retrieval before generation, not just a curriculum ordering choice. Also: the five-layer boundaries follow the one-directional dependency chain (ingestion never depends on anything downstream), which is what actually forces the build order.
**Confused by / open question:** none yet — Track A was concept-only, no code written.
**Next:** Track S — the end-to-end spike. Minimal ingestion on ~5 sample docs, embed + store in Chroma, naive top-k retrieval, simple grounded prompt to Gemini Flash-Lite, manual check against a few eval questions.

---

### 2026-07-26
**Did:** Set up repo scaffold (README, .gitignore, requirements, CLAUDE.md, docs structure), defined the free-tier stack and hardware constraints.
**Learned:** Gemini free-tier quotas are per model and per call, not per "question" — Flash-Lite (15 RPM/1,000 per day) has far more headroom than Pro (5 RPM/100 per day), which explains why an earlier project ran out fast.
**Confused by / open question:** none yet — haven't written any pipeline code.
**Next:** Phase 0 — write real evaluation questions in `docs/eval-questions.md`, pick the initial content source (small astronomy corpus).
