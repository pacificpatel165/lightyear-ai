# LightYear AI

A production-ready, RAG-based AI assistant for astronomy. LightYear AI understands natural-language astronomy questions, retrieves relevant knowledge from a curated corpus, generates accurate and explainable (cited) answers, and supports educational features like quizzes, flashcards, and learning recommendations.

This is a learning project built end-to-end on a $0/month stack — see `docs/architecture.md` for the full roadmap.

## Status

Early development. See `docs/eval-questions.md` for the target questions this system should answer well, and `docs/learning-log.md` for progress notes.

## Stack

- **Language:** Python 3.11+
- **Embeddings:** sentence-transformers (local, CPU)
- **Vector store:** Chroma (dev) / Qdrant Cloud free tier (hosted demo)
- **Generation:** Groq API free tier (`llama-3.1-8b-instant`, 14,400 req/day) as default, Gemini (`gemini-3.5-flash-lite`, 500 req/day) wired up as a secondary option — provider is a config switch (`GENERATION_PROVIDER` in `.env`), not a code change
- **Backend:** FastAPI
- **Evaluation:** RAGAS
- **Frontend:** Streamlit / Gradio (planned)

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
# fill in GROQ_API_KEY (default generation provider - free tier, 14,400 req/day)
# and optionally GEMINI_API_KEY (secondary/spot-check provider)
# also set ADMIN_USERNAME / ADMIN_PASSWORD to real values (not the
# admin/changeme placeholders) - these gate the API, see "Running" below
```

`pyproject.toml` is the source of truth for dependencies and tool config (pytest, ruff); `requirements.txt` is kept as a plain-pip fallback and should be regenerated (`uv export --format requirements-txt > requirements.txt` or `pip freeze > requirements.txt`) whenever `pyproject.toml` dependencies change.

## Testing

Unit tests live next to what they test conceptually (`tests/test_ingestion.py`, `tests/test_retrieval.py`, etc.); integration tests exercise the full ask-a-question loop against a small fixture corpus with the LLM mocked, so running the suite doesn't burn free-tier API quota.

```bash
pytest                                       # run the full suite
pytest --cov=src --cov-report=term-missing   # with coverage
```

## Running

The API (`src/api/main.py`) is guarded by HTTP Basic Auth on every route except `/health` (see `docs/decisions.md`, Concept 46) — set `ADMIN_USERNAME`/`ADMIN_PASSWORD` in `.env` before running locally, or every protected call returns `401`.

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

`API_BASE_URL` in `.env` controls which API it talks to — point it at your local `http://localhost:8000` (default) or at `https://lightyear-ai.onrender.com` to demo against the live deploy (expect a cold-start delay on the first call if it's been idle). The app opens on a login screen using the same `ADMIN_USERNAME`/`ADMIN_PASSWORD` as the API — credentials are verified by calling the real `/stats` route, not re-checked locally.

**Running both together:** the GUI needs the API running somewhere, so normally that's two terminals (`uvicorn` in one, `streamlit run` in the other). `run_local.py` starts what you ask for from one command and stops it all on one Ctrl+C - API only by default (local uvicorn), GUI opt-in, Docker opt-in as an alternative backend:

```bash
uv sync --extra dev --extra gui

uv run python run_local.py                     # uvicorn only (default)
uv run python run_local.py --gui                # uvicorn + Streamlit
uv run python run_local.py --docker              # docker compose up, API only
uv run python run_local.py --docker --build       # force a rebuild first
uv run python run_local.py --docker --gui        # docker compose + Streamlit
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
