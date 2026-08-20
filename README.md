# LightYear AI

A production-ready, RAG-based AI assistant for astronomy. LightYear AI understands natural-language astronomy questions, retrieves relevant knowledge from a curated corpus, generates accurate and explainable (cited) answers, and supports educational features like quizzes, flashcards, and learning recommendations.

This is a learning project built end-to-end on a $0/month stack — see `docs/architecture.md` for the full roadmap.

## Status

Early development. See `docs/eval-questions.md` for the target questions this system should answer well, and `docs/learning-log.md` for progress notes.

## Stack

- **Language:** Python 3.11+
- **Embeddings:** sentence-transformers (local, CPU)
- **Vector store:** Chroma (dev) / Qdrant Cloud free tier (hosted demo)
- **Generation:** Groq API free tier (`openai/gpt-oss-20b`, 1,000 req/day) as default, Gemini (`gemini-3.5-flash-lite`, 500 req/day) wired up as a secondary option — provider is a config switch (`GENERATION_PROVIDER` in `.env`), not a code change
- **Backend:** FastAPI
- **Evaluation:** RAGAS
- **Frontend:** Streamlit (Track G) and Gradio (Track I) — two independent local GUIs, both real HTTP clients of the FastAPI app, not shortcuts around it

## Project layout

```
lightyear-ai/
├── docs/           # architecture, decisions, learning log, eval questions
├── data/           # raw/ (original PDF/HTML/txt sources, gitignored) + processed/ (the real corpus, committed) + local runtime state (chroma_db/, flashcards.db)
├── src/
│   ├── ingestion/  # scraping, cleaning, chunking
│   ├── retrieval/  # embeddings, vector store, hybrid search, reranking
│   ├── generation/ # prompts, LLM calls, citations
│   ├── features/   # quizzes, flashcards, recommendations
│   ├── api/        # FastAPI app
│   └── gui/        # Streamlit app (Track G) - a real HTTP client of src/api
├── evals/          # RAGAS + retrieval benchmark run history
└── tests/          # pytest: unit tests per module + integration tests for the full RAG loop
```

## Setup

```bash
# clone
git clone git@github.com:pacificpatel165/lightyear-ai.git
cd lightyear-ai

# create environment (uv, recommended)
uv sync --extra dev
uv sync --extra dev --extra gui   # add --extra gui too if you also want the Streamlit app

# — or with plain venv/pip —
python3.11 -m venv .venv
source .venv/bin/activate      # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"        # or: pip install -e ".[dev,gui]"

# configure API keys + admin credentials
cp .env.example .env
# fill in GROQ_API_KEY (default generation provider - free tier, 1,000 req/day)
# and optionally GEMINI_API_KEY (secondary/spot-check provider)
# also set ADMIN_USERNAME / ADMIN_PASSWORD to real values (not the
# admin/changeme placeholders) - these gate the API, see "Running" below
```

`pyproject.toml` is the source of truth for dependencies and tool config (pytest, ruff); `requirements.txt` is kept as a plain-pip fallback and should be regenerated (`uv export --format requirements-txt > requirements.txt` or `pip freeze > requirements.txt`) whenever `pyproject.toml` dependencies change.

## Development & testing

**Quick loop:**

```bash
uv sync --extra dev --extra gui --extra ingest   # gui/ingest needed too - several test modules
                                                   # import src.gui/src.ingestion, which import
                                                   # gradio/streamlit/pypdf/trafilatura at module
                                                   # level; `uv sync --extra dev` alone leaves
                                                   # those test files failing to collect
uv run pytest                                     # run the full suite
uv run pytest --cov=src --cov-report=term-missing # with coverage
uv run ruff check .                               # lint (config lives in pyproject.toml)
```

Unit tests live next to what they test conceptually (`tests/test_ingestion.py`, `tests/test_retrieval.py`, etc.); integration tests exercise the full ask-a-question loop against a small fixture corpus with the LLM mocked, so running the full `pytest` suite never burns free-tier API quota.

**`dev.py` — the track-by-track dev runner.** For anything beyond `pytest` (live LLM spot-checks, the retrieval benchmark, RAGAS eval, a single track's tests in isolation), use `dev.py` instead of remembering individual module invocations:

```bash
cp .env.test.example .env.test   # one-time
uv run python dev.py             # always the same command - what runs is controlled by .env.test
```

`.env.test` is organized by this project's own tracks (B: ingestion, C: retrieval, D: generation, E: features, F: API/eval) — each has its own `TRACK_X_ENABLED` gate plus independent unit/integration/live-check toggles, e.g. flip on just `TRACK_C_ENABLED=true` + `TRACK_C_BENCHMARK=true` to run only the retrieval benchmark, or `TRACK_D_LLM=true` to make one real Groq/Gemini call and print the answer. `TEST_PROVIDER`/`TEST_RETRIEVAL` at the top of `.env.test` override `.env`'s `GENERATION_PROVIDER`/`RETRIEVAL_STRATEGY` for that run only — `.env` itself is untouched. Every flag defaults to `false`; nothing runs (and no quota is spent) until you turn something on. `.env.test` is gitignored, same as `.env`.

While iterating on chunking/embedding/retrieval outside of `dev.py` too — e.g. running the API locally by hand — set `SKIP_LLM_CALLS=true` in `.env` so `/ask`, `/quiz`, and `/flashcards` return a clearly-labeled stub instead of calling Groq/Gemini. Flip it back to `false` when you actually need a real generated answer.

## Running

The API (`src/api/main.py`) is guarded by HTTP Basic Auth on every route except `/health` (see `docs/decisions.md`, Concept 46) — set `ADMIN_USERNAME`/`ADMIN_PASSWORD` in `.env` before running locally, or every protected call returns `401`.

**Logging in — there is no separate GUI account system.** The Streamlit GUI's login screen (see [Streamlit GUI](#streamlit-gui-local-track-g) below) takes the *same* `ADMIN_USERNAME`/`ADMIN_PASSWORD` you set in `.env` for the API — there's no signup, no second password, no per-user accounts. Typing them into the GUI's login form just makes it call the real `GET /stats` route with those credentials as HTTP Basic Auth; a `200` logs you in, a `401` shows an error and keeps you on the login screen. If you can `curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/stats` and get a `200`, those same values will log you into the GUI.

### Local (no Docker)

```bash
uv run uvicorn src.api.main:app --reload
```

```bash
curl -i http://localhost:8000/health                                      # 200, no auth needed
curl -i http://localhost:8000/stats                                       # 401
curl -i -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/stats  # 200
```

Interactive docs at `http://localhost:8000/docs` — the page itself loads without credentials, but clicking "Try it out" → "Execute" on a protected route pops the browser's Basic Auth dialog.

Set `SKIP_LLM_CALLS=true` in `.env` while iterating on retrieval/chunking so `/ask`/`/quiz`/`/flashcards` don't burn real LLM quota — `src/generation/llm_client.py` returns a labeled stub instead.

### Docker (local)

The image bakes in the embedding model and the built vector index at build time (see `Dockerfile`), so it needs a rebuild whenever app code or the corpus changes — code edits aren't picked up live the way `--reload` is.

```bash
docker build -t lightyear-ai .
docker run -p 8000:8000 --env-file .env lightyear-ai
```

`--env-file .env` passes `GROQ_API_KEY`/`GEMINI_API_KEY`/`ADMIN_USERNAME`/`ADMIN_PASSWORD` etc. into the container the same way local dev reads them. One gotcha (see `docs/decisions.md`): don't quote values in `.env` — `docker run --env-file` doesn't strip quotes the way `python-dotenv` does, and a quoted value gets passed through corrupted.

Verify the same way as local:

```bash
curl -i http://localhost:8000/health
curl -i -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/stats
```

### Render (live deploy)

Deployed via the checked-in Blueprint (`render.yaml`) at `lightyear-ai.onrender.com`. `autoDeploy: true` means every push to the connected branch rebuilds and redeploys automatically — no manual step beyond `git push`.

Secrets (`GROQ_API_KEY`, `GEMINI_API_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`) are `sync: false` in `render.yaml` — set with real values once via the service's **Environment** tab in the Render dashboard, never written to the repo. If new `envVars` entries are added to `render.yaml` after the Blueprint already exists (as happened for the admin credentials), check that tab after the next deploy — Render may prompt automatically, or they may need to be added by hand.

```bash
curl -i https://lightyear-ai.onrender.com/health                                       # 200
curl -i https://lightyear-ai.onrender.com/stats                                        # 401
curl -i -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" https://lightyear-ai.onrender.com/stats   # 200
```

If the service has been idle 15+ minutes it's spun down on the free tier — the first request eats a 30-60s cold start regardless of auth. Use the dashboard's **Suspend** action to take it fully offline between demo sessions.

### Streamlit GUI (local, Track G)

A local-only GUI (`src/gui/streamlit_app.py`) for generating quizzes, creating/reviewing flashcards, checking recommendations, and viewing stats — a real HTTP client of the FastAPI app, not a shortcut around it (see `docs/decisions.md`, Concept 48). Requires the API to be running somewhere it can reach.

```bash
uv sync --extra gui                        # installs streamlit + requests, one-time
uv run streamlit run src/gui/streamlit_app.py
```

`API_BASE_URL` in `.env` controls which API it talks to — point it at your local `http://localhost:8000` (default) or at `https://lightyear-ai.onrender.com` to demo against the live deploy (expect a cold-start delay on the first call if it's been idle).

**Logging in:** the app opens on a login screen. Enter the same `ADMIN_USERNAME`/`ADMIN_PASSWORD` you set in `.env` (not `admin`/`changeme` — those are just placeholders). There's no separate signup or account — submitting the form calls the real `GET /stats` route with what you typed as HTTP Basic Auth: a `200` logs you in and drops you into the app, a `401` shows an error and leaves you on the login screen. If login fails, first confirm the API itself is reachable and the credentials work via `curl` (see the Local/Docker sections above) before suspecting the GUI. Once logged in, the sidebar has a live health-status dot (rechecked every 30s, not on every interaction, to avoid burning rate-limit quota) and a **Log out** button that clears the session and returns you to the login screen.

Once logged in, the sidebar radio switches between five views: **Quiz**, **Flashcards**, **Review**, **Recommendations**, **Stats**.

### Gradio GUI (local, Track I)

A second local GUI (`src/gui/gradio_app.py`), running alongside Streamlit rather than replacing it — same HTTP-client-of-the-API architecture, but a single dense page (login gate, then a tab per route) instead of a sidebar-navigated app, and it covers `/ask` (chat), which Streamlit never got a tab for.

```bash
uv sync --extra gui                        # gradio is part of the gui extra, same install as Streamlit
uv run python -m src.gui.gradio_app
```

Opens at `http://localhost:7860`. Same login model as Streamlit: enter `ADMIN_USERNAME`/`ADMIN_PASSWORD` from `.env` — the form calls the real `GET /stats` route, `200` logs you in (Enter or the button both work), `401` shows an error. Credentials are held only in-memory for the session (`gr.State`), never written to disk. The login form is a centered, fixed-width card rather than full page width, and the logged-in shell is similarly centered at a readable max-width, both over a starfield background. Once logged in, tabs across the top cover **Ask** (chat), **Quiz**, **Flashcards** (create + due + review), **Recommendations**, and **Stats** — the Ask, Quiz, and Flashcards tabs each show a hint listing topics with real corpus coverage (Mars, the Sun, Saturn, galaxies, etc. — see `data/licenses.md` for the full source list), since an off-corpus topic otherwise just silently returns "no content found."

**Public sharing (Track I, Concept 65):** the app is designed for this — credentials live only in `gr.State`, never on disk, so a public URL still requires the real admin credentials, same gate as local use. Two options:

- **Temporary tunnel:** set `GRADIO_SHARE=true` in `.env` (defaults to `false` — a plain run never accidentally opens a public tunnel) and run `uv run python -m src.gui.gradio_app` as usual. Gradio prints a public `*.gradio.live` URL alongside the local one; it expires after 72 hours or when the process stops. No extra setup, but it's temporary and depends on your machine staying on and connected.
- **Permanent link (Hugging Face Spaces, not yet set up):** would need a Space with `gradio` as the SDK, `src/gui/gradio_app.py`'s contents (or an import of it) as the entry point, `gradio`/`requests`/`python-dotenv` in its `requirements.txt`, and `API_BASE_URL` set to the **live Render deploy**, not `localhost` — a hosted Space can't reach your machine. `ADMIN_USERNAME`/`ADMIN_PASSWORD` would need to be set as Space secrets, not committed. This is documented as the path, not yet actually deployed — doing so is a real follow-up, not required for local/tunnel use.

### Verifying the features

A quick walkthrough to confirm each piece actually works end-to-end, either through the GUI or via `curl` directly against the API. All `curl` examples assume `ADMIN_USERNAME`/`ADMIN_PASSWORD` are exported in your shell (`export ADMIN_USERNAME=... ADMIN_PASSWORD=...`) and the API is running at `localhost:8000`.

**Quiz** — generates a multiple-choice question grounded in the corpus for a given topic.

- GUI: **Quiz** tab → enter a topic (e.g. `Mars`, `the-milky-way` — see `TRACK_E_LLM_TOPIC` in `.env.test.example` for the full list of topics with real corpus coverage) → generate → confirm a question, four options, and a citation back to a source chunk appear.
- API: `curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://localhost:8000/quiz -H "Content-Type: application/json" -d '{"topic": "Mars"}'` → expect `200` with a JSON quiz question. An unknown/uncovered topic returns `404`.

**Flashcards (create + review)** — generates a front/back flashcard tied to a source chunk, then exercises it through the SM-2 spaced-repetition scheduler.

- GUI: **Flashcards** tab → enter a topic → create → confirm a new card appears with a source citation. Then switch to the **Review** tab, reveal the answer, and grade it (0–5) → confirm the card's next-due date updates and it drops out of the due list until then.
- API:
  ```bash
  curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://localhost:8000/flashcards \
       -H "Content-Type: application/json" -d '{"topic": "Mars"}'          # create -> id, front, back, source_chunk_id
  curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/flashcards/due  # list due cards, should include the new one
  curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://localhost:8000/flashcards/1/review \
       -H "Content-Type: application/json" -d '{"grade": 4}'               # review card id 1 -> updated schedule
  ```

**Recommendations** — suggests what to study next based on real flashcard review state (no LLM call).

- GUI: **Recommendations** tab → confirm a list appears (empty is expected on a fresh install with no flashcards reviewed yet — create and review a few flashcards first, then revisit).
- API: `curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/recommendations`

**Stats** — quota/cost visibility: real LLM calls made by this process, per provider.

- GUI: **Stats** tab → confirm call counts appear and go up after you generate a quiz/flashcard.
- API: `curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/stats`

**Ask** (Gradio's **Ask** tab, or API/`docs` directly — no Streamlit tab for this one) — the core RAG question-answering route:

```bash
curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://localhost:8000/ask \
     -H "Content-Type: application/json" -d '{"question": "How far is Proxima Centauri from Earth?"}'
```

Expect a cited answer plus `hallucinated_citations` (should be `[]` for a well-grounded answer). If `SKIP_LLM_CALLS=true` is set in `.env`, every LLM-backed route above (`/ask`, `/quiz`, `/flashcards`) returns a clearly-labeled stub instead of a real answer — unset it first if you want to verify real generation.

**Running both together:** each GUI needs the API running somewhere, so normally that's two terminals (`uvicorn` in one, `streamlit run`/`python -m src.gui.gradio_app` in the other). `run_local.py` starts what you ask for from one command and stops it all on one Ctrl+C - API only by default (local uvicorn), each GUI opt-in independently, Docker opt-in as an alternative backend:

```bash
uv sync --extra dev --extra gui

uv run python run_local.py                     # uvicorn only (default)
uv run python run_local.py --gui                # uvicorn + Streamlit
uv run python run_local.py --gradio             # uvicorn + Gradio
uv run python run_local.py --gui --gradio       # uvicorn + both GUIs
uv run python run_local.py --docker             # docker compose up, API only
uv run python run_local.py --docker --build     # force a rebuild first
uv run python run_local.py --docker --gui       # docker compose + Streamlit
```

`--docker` runs the real `Dockerfile` image (via `docker-compose.yml`, closer to what Render runs) instead of local uvicorn - slower to start, no `--reload`, but a better smoke test before pushing. Compose only builds on the first `up`; it reuses the existing image on later runs unless you pass `--build`, so day-to-day `--docker` use doesn't rebuild every time.

## Adding corpus content (Track H)

The app only ever reads `data/processed/**/*.txt` (`load_documents()`'s default) — that's the real, uniform corpus, one clean `.txt` file per source. `data/raw/` holds the *original, unmodified* source material in whatever format it arrived in (`.pdf`, `.html`) and is gitignored — large, re-fetchable from the source URL, never read directly by the app.

**Folder layout (Track H, Concept 57).** Sources can be organized into topic/subtopic folders, e.g. `data/raw/saturn/facts.html`, `data/raw/saturn/moons.html`, `data/raw/galaxies/andromeda-star-formation.html`. Both converters mirror whatever folder structure `data/raw/` uses under `data/processed/` (same relative path, `.txt` extension). A document's id — the string used in retrieval citations and eval questions — is derived once, at load time, by `loader.py`'s `doc_id_from_path()`: **the outermost folder is always dropped as an organizational umbrella, and everything below it (plus the filename) is joined with hyphens.** So `data/raw/planets/saturn/facts.html` → id `saturn-facts`; `data/raw/planets/saturn/moons/titan.html` → id `saturn-moons-titan`; a loose file directly in `data/raw/` with no folder → id is just its stem, same as before this convention existed. This means nesting a new source one folder deep under a sensible umbrella (`planets/`, `universe/`, etc.) never collides with an existing flat id — it's a strict generalization, not a new scheme requiring migration. One real limitation: ids are only guaranteed unique if folder names below the umbrella don't repeat across two *different* umbrellas (e.g. `planets/saturn/facts` and `moons-catalog/saturn/facts` would both become `saturn-facts`) — not a realistic risk at this corpus's size, but worth knowing rather than assuming it's collision-proof.

Multiple raw files under the same folder are **not** automatically combined into one document — each stays its own citation-traceable source. If two files are genuinely fragments of the same page, combine them into one raw file before ingestion; don't rely on generic names like `fact_1.html`/`fact_2.html` and expect the pipeline to merge them.

To add a new source:

```bash
uv sync --extra ingest   # installs pypdf + trafilatura, one-time

# 1. Save the original file into data/raw/, optionally inside a topic folder
#    (download the PDF, or save the page's HTML)
# 2. Convert it into data/processed/ (recurses into subfolders automatically)
uv run python -m src.ingestion.convert_pdf   # every data/raw/**/*.pdf -> data/processed/**/*.txt
uv run python -m src.ingestion.convert_web   # every data/raw/**/*.html -> data/processed/**/*.txt

# 3. Rebuild the vector index so retrieval picks up the new content
uv run python -m src.ingestion.build_index
```

Add a row to `data/licenses.md` for the new source *before* committing it — every corpus entry needs its license tracked, PDF/HTML sources included. Hand-written `.txt` with no separate "raw" form (like the original 5 files) goes straight into `data/processed/` — there's nothing to convert.

**Renaming, moving, or removing a raw source is a manual two-step, not one.** Both converters only ever *write* `data/processed/*.txt` — they never delete stale output. If you rename `data/raw/foo.html` to `data/raw/foo-bar.html` (or move it into a different topic folder — structurally the same kind of change), re-running `convert_web` writes a new output but leaves the old one sitting there untouched, now an orphaned duplicate of the same content under two ids — this silently splits retrieval relevance between the two and *will* show up as a real accuracy drop in `retrieval_benchmark.py`, not just clutter. Always delete the old `data/processed/{old-path}.txt` by hand as part of the rename/move/removal, then rebuild the index.

## License

MIT — see `LICENSE`. Note: the astronomy *content* ingested into `data/` may carry its own licenses; see `data/licenses.md` for source-by-source tracking.
