# LightYear AI

A production-ready, RAG-based AI assistant for astronomy. LightYear AI understands natural-language astronomy questions, retrieves relevant knowledge from a curated corpus, generates accurate and explainable (cited) answers, and supports educational features like quizzes, flashcards, and learning recommendations.

This is a learning project built end-to-end on a $0/month stack — see `docs/architecture.md` for the full roadmap, `docs/learning-plan.md` for how it's being built concept by concept, and `docs/decisions.md` for the reasoning behind every nontrivial choice below.

## Status

Early development. See `docs/eval-questions.md` for the target questions this system should answer well, and `docs/learning-log.md` for progress notes.

## Architecture

Everything flows in one direction — ingest once, retrieve and generate on every request:

```
data/raw/ (PDF/HTML, gitignored)
        │  convert_pdf.py / convert_web.py
        ▼
data/processed/ (clean .txt, committed — the real corpus)
        │  chunker.py
        ▼
embedder.py (sentence-transformers, local/CPU)
        │
        ▼
Chroma vector store (data/chroma_db/) ── + BM25 (in-memory) ── + cross-encoder reranker
        │
        ▼
retriever.py  →  prompt.py (grounded, cited prompt)  →  llm_client.py  →  Groq / Gemini
        │                                                      ▲
        │                                          this whole path IS /ask -
        │                                          the core "answer my question,
        │                                          with citations" route
        ▼
FastAPI app (src/api/main.py) — one route per capability, HTTP Basic Auth on every route but /health
        │
        ├── POST /ask         — the retrieval → generation path above, end to end
        │
        ├── src/features/  — quiz, flashcards + SM-2 spaced repetition, recommendations
        │                    (flashcards.db, a local SQLite file)
        │                    POST /quiz · POST /flashcards · GET /flashcards/due ·
        │                    POST /flashcards/{id}/review · GET /recommendations
        │
        └── two independent GUI clients, both real HTTP clients of the API above,
            neither one calls src/ code directly:
              ├── Streamlit app  (src/gui/streamlit_app.py, Track G) - Ask as a chat view
              └── Gradio app     (src/gui/gradio_app.py, Track I)   - Ask as a chat tab
```

**Layers, briefly:**

- **Ingestion** (`src/ingestion/`) — one-time, offline. Raw PDFs/HTML get converted to clean `.txt`, chunked, embedded, and indexed. Nothing here runs on a live request.
- **Retrieval** (`src/retrieval/`) — vector similarity (Chroma), optionally fused with BM25 keyword search (`RETRIEVAL_STRATEGY=hybrid`) and re-scored by a cross-encoder (`RETRIEVAL_STRATEGY=reranked`). Configurable per `.env`, benchmarked against `docs/eval-questions.md` via `retrieval_benchmark.py`.
- **Generation** (`src/generation/`) — builds a grounded, cite-your-sources prompt from the retrieved chunks and calls an LLM. Provider is a config switch (`GENERATION_PROVIDER=groq|gemini` in `.env`), not a code change — see `llm_client.py`.
- **Ask** (`POST /ask`, in `src/api/main.py`) — the flagship capability: retrieval + generation wired together into one route, with multi-turn session memory (`src/generation/session.py`) and hallucinated-citation checking (`validate_citations()`) on every answer. Both GUIs have a dedicated chat view for it — see [Running → GUIs](#guis-pick-one-or-both).
- **Features** (`src/features/`) — quiz generation, flashcards with SM-2 spaced repetition, and rule-based (not ML) study recommendations. Flashcard state lives in a local SQLite file, `data/flashcards.db`.
- **API** (`src/api/main.py`) — the only thing either GUI or an external caller talks to. Every route except `GET /health` requires HTTP Basic Auth (`ADMIN_USERNAME`/`ADMIN_PASSWORD`), plus a hand-rolled rate limiter and basic input-length caps. See `docs/decisions.md` (Concept 46) for why Basic Auth with one shared credential, not per-user accounts or OAuth — this is a single-user personal project, not a multi-tenant product.
- **GUIs** (`src/gui/`) — Streamlit and Gradio are both thin, optional clients of the API above (via `src/gui/api_client.py`), never a shortcut into `src/` directly. Pick whichever fits the moment — see [Running → GUIs](#guis-pick-one-or-both) below for what each one actually gives you.

**External services:** Groq (default, `openai/gpt-oss-20b`, free tier) and Gemini (secondary/spot-check) for generation — both wired through the same `llm_client.py`, so swapping providers is a `.env` edit, not a code change. Everything else (embeddings, vector search, reranking, SQLite) runs locally, no external API needed.

## Stack

- **Language:** Python 3.11+ (dev pinned to 3.12, see `.python-version`)
- **Embeddings:** sentence-transformers (local, CPU)
- **Vector store:** Chroma (dev) / Qdrant Cloud free tier (hosted demo)
- **Generation:** Groq API free tier (`openai/gpt-oss-20b`, 1,000 req/day) as default, Gemini (`gemini-3.5-flash-lite`, 500 req/day) as a secondary option
- **Backend:** FastAPI, HTTP Basic Auth, rate limiting
- **Evaluation:** RAGAS + a hand-rolled retrieval benchmark
- **Frontend:** Streamlit (Track G) and Gradio (Track I) — see the architecture section above
- **Deployment:** Docker (local Compose or Render's free tier)

## Project layout

```
lightyear-ai/
├── docs/           # architecture, decisions, learning log, eval questions
├── data/           # raw/ (original PDF/HTML sources, gitignored) + processed/ (the real corpus, committed) + local runtime state (chroma_db/, flashcards.db)
├── src/
│   ├── ingestion/  # scraping, cleaning, chunking
│   ├── retrieval/  # embeddings, vector store, hybrid search, reranking
│   ├── generation/ # prompts, LLM calls, citations
│   ├── features/   # quizzes, flashcards, recommendations
│   ├── api/        # FastAPI app - auth, rate limiting, routes
│   └── gui/        # Streamlit + Gradio apps - real HTTP clients of src/api
├── evals/          # RAGAS + retrieval benchmark run history
└── tests/          # pytest: unit tests per module + integration tests for the full RAG loop
```

## Setup

`uv` is the only supported way to install this project — `pyproject.toml`/`uv.lock` are the source of truth for dependencies.

```bash
git clone git@github.com:pacificpatel165/lightyear-ai.git
cd lightyear-ai

uv sync --extra dev --extra gui     # dev = pytest/ruff, gui = Streamlit + Gradio
                                    # add --extra ingest too if you'll be adding corpus
                                    # content (pypdf/trafilatura, see "Adding corpus
                                    # content" below)

cp .env.example .env
# fill in GROQ_API_KEY (default generation provider - free tier, 1,000 req/day)
# and optionally GEMINI_API_KEY (secondary/spot-check provider)
# also set ADMIN_USERNAME / ADMIN_PASSWORD to real values (not the
# admin/changeme placeholders) - these gate the API, see "Running" below
```

## Running

The API (`src/api/main.py`) is guarded by HTTP Basic Auth on every route except `/health` — set `ADMIN_USERNAME`/`ADMIN_PASSWORD` in `.env` before running locally, or every protected call returns `401`. Both GUIs use the *same* credentials — there's no separate signup, second password, or per-user accounts; logging into a GUI just means it calls the real `GET /stats` route with what you typed (`200` = correct, `401` = wrong).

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

Set `SKIP_LLM_CALLS=true` in `.env` while iterating on retrieval/chunking so `/ask`/`/quiz`/`/flashcards` don't burn real LLM quota — a clearly-labeled stub is returned instead.

**Or, one command for API + either/both GUIs together** — `run_local.py` starts everything and stops it all on one Ctrl+C:

```bash
uv run python run_local.py                        # uvicorn only (default)
uv run python run_local.py --streamlit            # uvicorn + Streamlit
uv run python run_local.py --gradio               # uvicorn + Gradio
uv run python run_local.py --streamlit --gradio   # uvicorn + both GUIs
```

### Docker (Compose)

One image (`Dockerfile`) runs three modes — `api`, `streamlit`, `gradio` — selected by `docker-entrypoint.sh` reading its first argument. `docker-compose.yml` defines all three as services; `api` always starts, `streamlit`/`gradio` are opt-in **profiles** so a plain `docker compose up` only brings up the API:

```bash
docker compose up                                                # API only
docker compose --profile streamlit up                            # API + Streamlit
docker compose --profile gradio up                               # API + Gradio
docker compose --profile streamlit --profile gradio up           # API + both GUIs
docker compose --profile streamlit --profile gradio up --build   # ...and force a rebuild first
```

`run_local.py --docker` wraps the exact same commands, so the flags stay identical whether you're running locally or in Docker:

```bash
uv run python run_local.py --docker                                # API only
uv run python run_local.py --docker --streamlit                    # API + Streamlit
uv run python run_local.py --docker --gradio                       # API + Gradio
uv run python run_local.py --docker --streamlit --gradio           # API + both GUIs
uv run python run_local.py --docker --streamlit --gradio --build   # ...and force a rebuild first
```

**Fast iteration, not a slow rebuild every time.** The image bakes in the embedding model download and the built vector index (`data/chroma_db/`) — necessary, since Render's free tier has no persistent disk, but slow if it happened on every `docker compose up`. `docker-compose.override.yml` is loaded automatically (Compose's own convention, no flag needed) and bind-mounts `src/` into the running container with `uvicorn --reload` enabled, so a code edit shows up immediately — only dependency, embedding-model, or corpus changes need an actual rebuild (`--build`). To test against the real, fully-baked image instead (no live reload, closer to what Render runs — a genuine pre-push smoke test):

```bash
docker compose -f docker-compose.yml up   # skips docker-compose.override.yml
```

One accepted tradeoff, recorded in `docs/decisions.md`: the single shared image installs Streamlit *and* Gradio even when only running the `api` service (including the Render deploy) — simpler than maintaining a second, leaner Dockerfile just for that, at this project's scale.

**`docker compose down` needs the same `--profile` flags you started with, or it won't fully shut down.** Compose profiles apply to `down` exactly like `up` — a service gated behind a profile isn't "in scope" for a command that doesn't name that profile, so a plain `docker compose down` after `docker compose --profile streamlit --profile gradio up` only touches `api` (no profile) and leaves `streamlit`/`gradio` running. You'll see `Network lightyear-ai_default Resource is still in use` as the tell, since Compose can't remove a network that other, still-running containers are attached to.

```bash
docker compose --profile streamlit --profile gradio down   # matches how it was started - shuts everything down
```

If you're already stuck (some containers still running, `down` keeps failing on the network), either re-run `down` with the matching profile flags, or just remove the leftover containers directly and move on:

```bash
docker compose ps -a                          # see what's still there
docker rm -f lightyear-ai-streamlit-1 lightyear-ai-gradio-1   # or whichever containers docker ps shows
docker compose down                            # network now has nothing attached, this succeeds
```

`--env-file`/`env_file:` gotcha (see `docs/decisions.md`): don't quote values in `.env` — Docker doesn't strip quotes the way `python-dotenv` does, and a quoted value gets passed through corrupted.

### Running in the background

Everything above runs in the foreground by default (the terminal stays attached, Ctrl+C stops it) - useful while you're actively watching logs, less useful if you want your terminal back.

**Docker Compose** has real detached-mode support - use it:

```bash
docker compose --profile streamlit --profile gradio up --build -d    # -d = detached, returns immediately
docker compose ps                                                    # confirm what's running
docker compose logs -f gradio                                        # re-attach to one service's logs
docker compose --profile streamlit --profile gradio down             # stop everything - same profile flags as `up`
```

That last line has to repeat the same `--profile` flags used on `up` — see the profile gotcha above. A plain `docker compose down` here would only stop `api` and leave `streamlit`/`gradio` running, with `down` then failing to remove the network because those containers are still attached to it.

`run_local.py --docker` does **not** currently pass through `-d` - it always runs in the foreground and manages the process lifecycle itself (so its own Ctrl+C → `docker compose down` cleanup works). For a background Docker run, call `docker compose` directly with `-d` as shown above instead of going through `run_local.py`.

**Local (no Docker)** has no built-in daemonization - `uvicorn`, `streamlit`, and `gradio_app.py` are all meant to be run attached to a terminal (or via `run_local.py`, which is the same thing for multiple processes at once). To actually background a local run on Linux/macOS, use the shell's own tools:

```bash
nohup uv run uvicorn src.api.main:app > api.log 2>&1 &
nohup uv run streamlit run src/gui/streamlit_app.py > streamlit.log 2>&1 &
nohup uv run python -m src.gui.gradio_app > gradio.log 2>&1 &
# later: tail -f gradio.log, or `jobs` / `kill %1` to manage them
```

This isn't wired into `run_local.py` itself (it's meant for the "one command, one terminal, Ctrl+C stops everything" case) - for anything more permanent than a demo session, Docker's `-d` above or a real process manager (systemd, pm2, etc.) is the better fit.

### Render (live deploy)

Deployed via the checked-in Blueprint (`render.yaml`) at `lightyear-ai.onrender.com`. `autoDeploy: true` means every push to the connected branch rebuilds and redeploys automatically — no manual step beyond `git push`.

Secrets (`GROQ_API_KEY`, `GEMINI_API_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`) are `sync: false` in `render.yaml` — set with real values once via the service's **Environment** tab in the Render dashboard, never written to the repo.

```bash
curl -i https://lightyear-ai.onrender.com/health                                       # 200
curl -i -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" https://lightyear-ai.onrender.com/stats   # 200
```

If the service has been idle 15+ minutes it's spun down on the free tier — the first request eats a 30-60s cold start regardless of auth. Use the dashboard's **Suspend** action to take it fully offline between demo sessions.

### GUIs: pick one or both

Both are optional, both are real HTTP clients of the API (never a shortcut into `src/` directly), and both use the same login. They're not redundant — they trade off differently:

| | **Streamlit** | **Gradio** |
|---|---|---|
| Layout | Sidebar navigation, one view at a time | Single dense page, a tab per route |
| Best for | A quick admin-style console | A richer, single-page experience with a public-sharing option |
| Covers | Ask (chat), Quiz, Flashcards, Review, Recommendations, Stats | Ask (chat), Quiz, Flashcards (create+due+review), Recommendations, Stats |
| Sharing | Local only | Local, or a public tunnel (`GRADIO_SHARE=true`) / Hugging Face Spaces |
| Port | `:8501` | `:7860` |

**Streamlit** — sidebar-navigated, six views:

```bash
uv run streamlit run src/gui/streamlit_app.py
```

Opens at **http://localhost:8501**. The sidebar shows a live health-status dot (rechecked every 30s to avoid burning rate-limit quota) and a **Log out** button.

| | | |
|---|---|---|
| ![Streamlit - Login](docs/screenshots/streamlit-login.png) | ![Streamlit - Ask](docs/screenshots/streamlit-ask.png) | ![Streamlit - Quiz](docs/screenshots/streamlit-quiz.png) |
| Login screen | Ask view, mid-conversation | Quiz view |

*(Placeholders — see `docs/screenshots/README.md` for the exact filenames to drop your own screenshots in.)*

**Gradio** — one page, tabs across the top, styled with a space-themed background:

```bash
uv run python -m src.gui.gradio_app
```

Opens at **http://localhost:7860**. Each topic-driven tab (Ask, Quiz, Flashcards) shows a hint listing topics with real corpus coverage (Mars, the Sun, Saturn, galaxies, etc. — see `data/licenses.md` for the full source list), since an off-corpus topic otherwise just silently returns "no content found."

| | | |
|---|---|---|
| ![Gradio - Login](docs/screenshots/gradio-login.png) | ![Gradio - Ask](docs/screenshots/gradio-ask.png) | ![Gradio - Quiz](docs/screenshots/gradio-quiz.png) |
| Login screen | Ask tab, mid-conversation | Quiz tab |

*(Placeholders — same as above, see `docs/screenshots/README.md`.)*

**Public sharing (Gradio only):** credentials live only in-memory for the session, never on disk, so a public URL still requires the real admin credentials — same gate as local use.

- **Temporary tunnel:** set `GRADIO_SHARE=true` in `.env` (default `false`) and run as usual — Gradio prints a public `*.gradio.live` URL alongside the local one, expiring after 72 hours or when the process stops.
- **Permanent link (Hugging Face Spaces, documented but not yet set up):** would need a Space with `gradio` as the SDK, this app as the entry point, `gradio`/`requests`/`python-dotenv` in its `requirements.txt`, `API_BASE_URL` pointed at the **live Render deploy** (a hosted Space can't reach your machine), and `ADMIN_USERNAME`/`ADMIN_PASSWORD` as Space secrets, not committed.

**Finding the public URL once `GRADIO_SHARE=true` is set.** Gradio prints it to stdout only *after* the app finishes starting - not before, and not anywhere else (no separate log file, no API endpoint that reports it). Where to look depends on how you started it:

- **Local (no Docker):** it's just in the terminal you ran `uv run python -m src.gui.gradio_app` in — look for two lines near the bottom of the startup output:
  ```
  Running on local URL:  http://127.0.0.1:7860
  Running on public URL: https://<random-id>.gradio.live
  ```
- **Docker, foreground (`docker compose --profile gradio up [--build]`):** same two lines, but interleaved with every other service's logs and prefixed `gradio-1  |`. On a `--build` run this is easy to miss — the build output for all three services can be hundreds of lines, and the "Running on public URL" line only appears once, right after the build finishes and the container actually starts. Search for it instead of scrolling:
  ```bash
  docker compose --profile gradio up --build 2>&1 | tee compose.log   # save the run's full output...
  grep -i "public url" compose.log                                     # ...then search it
  ```
- **Docker, detached (`-d`) or already running:** the startup output already scrolled by (or was never attached in your terminal) - fetch it from the container's own logs instead:
  ```bash
  docker compose logs gradio | grep -i "public url"
  # or watch it live as the container (re)starts:
  docker compose logs -f gradio
  ```
- **If nothing shows up:** confirm `GRADIO_SHARE` actually reached the container - `docker compose exec gradio env | grep GRADIO_SHARE` should print `GRADIO_SHARE=true`. If it prints `false`/nothing, the value in `.env` either isn't `true` (accepted values: `1`/`true`/`yes`/`on`, case-insensitive - see `gradio_app.py`'s `_share_enabled()`) or the container was started before `.env` was edited - `env_file:` is read at container *start*, not live, so recreate it (`docker compose up --force-recreate gradio`) after changing `.env`.

**Known issue: the public tunnel can fail silently in Docker even when `GRADIO_SHARE` is correctly `true`.** Confirmed on this project: `docker compose logs gradio` showed the `tunnel-request` HTTP call succeed (200 OK) and the `frpc_linux_amd64` binary download complete, but neither `Running on local URL` nor `Running on public URL` ever printed afterward. Likely cause: Gradio spawns `frpc` as a subprocess and only prints the URL once it reads a specific success line back from `frpc`'s own stdout via a pipe - and that pipe can sit block-buffered forever when it isn't attached to a real terminal, which is exactly what `docker compose logs`'s non-TTY capture is. So `frpc` may well be connected fine; its (and Gradio's) output just never flushes to where `docker compose logs` can see it. The identical code, run locally with `uv run python -m src.gui.gradio_app` in a real terminal, prints both URLs correctly within a couple seconds - not yet confirmed which layer is actually swallowing the output, just narrowed down to "somewhere between the container's non-TTY stdout and Docker's log capture" (same general category as the bind-mount `inotify` gotcha above, not a bug in this repo's code).

Not yet root-caused or fixed - if you hit this, the reliable workaround is to run Gradio *outside* Docker when you need a public link, while the API (and Streamlit, if you want it) stay in Docker. Two important things this workaround requires that are easy to miss:

- **The process has to stay running for the URL to keep working.** The tunnel is a subprocess of `python -m src.gui.gradio_app` - killing that process (Ctrl+C, closing the terminal) kills the tunnel with it. There's no way to start it, grab the URL, and close it; whatever is using the public link needs the process alive for as long as the link needs to work.
- **Stopping/starting the Docker container doesn't help once you've moved to the host.** `docker compose stop gradio` / `start gradio` only matters for switching *which* copy (container vs host) is running - it has no effect on a tunnel you already started locally, and restarting the container won't resurrect a URL from a process you killed. Each fresh run gets a brand-new random `*.gradio.live` URL; the old one is just gone.

```bash
# 1. If the gradio container is already running, stop it - two copies
#    fighting over port 7860 otherwise:
docker compose stop gradio

# 2. Make sure GRADIO_SHARE=true is set in .env, then run Gradio locally,
#    detached so it survives closing this terminal, with its output
#    saved to a file so you can grab the URL without watching it live:
nohup uv run python -m src.gui.gradio_app > gradio.log 2>&1 &

# 3. Grab the URL once it appears (usually within a few seconds):
grep -i "public url" gradio.log

# 4. When you're done sharing, find and stop that background process -
#    this is what actually kills the tunnel:
pkill -f "src.gui.gradio_app"
```

The host's `localhost:8000` reaches the `api` container fine since its port is published; the tunnel then runs on the host's own network stack, which is the exact combination already confirmed working. Switching back to the containerized Gradio afterward is `docker compose start gradio`.

`API_BASE_URL` in `.env` controls which API either GUI talks to — `http://localhost:8000` (default) or `https://lightyear-ai.onrender.com` to demo against the live deploy (expect a cold-start delay if it's been idle).

### Verifying the features

A quick walkthrough to confirm each piece actually works — through Streamlit (**http://localhost:8501**), Gradio (**http://localhost:7860**), or `curl` directly against the API (**http://localhost:8000**). `curl` examples assume `ADMIN_USERNAME`/`ADMIN_PASSWORD` are exported (`export ADMIN_USERNAME=... ADMIN_PASSWORD=...`).

**Quiz** — a multiple-choice question grounded in the corpus for a given topic.

- Streamlit: **Quiz** view → enter a topic → **Generate quiz** → confirm a question, options, and a source citation appear.
- Gradio: **Quiz** tab → enter a topic (see the tab's own topic hint) → **Generate quiz** → same result.
- curl:
  ```bash
  curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://localhost:8000/quiz \
       -H "Content-Type: application/json" -d '{"topic": "Mars"}'   # 200; 404 if the topic isn't covered
  ```

**Flashcards (create + review)** — a front/back card tied to a source chunk, exercised through the SM-2 scheduler.

- Streamlit: **Flashcards** view → create one, then switch to **Review** → grade it (0–5) → confirm it drops off the due list.
- Gradio: **Flashcards** tab → create one → **Load due flashcards** → pick it → **Show answer** → grade → **Submit grade**.
- curl:
  ```bash
  curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://localhost:8000/flashcards \
       -H "Content-Type: application/json" -d '{"topic": "Mars"}'          # create -> id, front, back, source_chunk_id
  curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/flashcards/due  # list due cards
  curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://localhost:8000/flashcards/1/review \
       -H "Content-Type: application/json" -d '{"grade": 4}'               # review card id 1 -> updated schedule
  ```

**Recommendations** — study suggestions from real flashcard review state, no LLM call.

- Streamlit: **Recommendations** view → refreshes automatically on load.
- Gradio: **Recommendations** tab → **Refresh**.
- curl: `curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/recommendations`

**Stats** — real LLM calls made by this process, per provider.

- Streamlit: **Stats** view.
- Gradio: **Stats** tab → **Refresh**.
- curl: `curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" http://localhost:8000/stats`

**Ask** — the core RAG question-answering route, a real multi-turn chat in both GUIs.

- Streamlit: **Ask** view → type a question in the chat box at the bottom → confirm a cited answer appears, and a follow-up question keeps the same conversation.
- Gradio: **Ask** tab → same flow.
- curl (no conversation history, one-off):
  ```bash
  curl -u "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST http://localhost:8000/ask \
       -H "Content-Type: application/json" -d '{"question": "How far is Proxima Centauri from Earth?"}'
  ```

Expect a cited answer plus `hallucinated_citations` (should be `[]` for a well-grounded answer). If `SKIP_LLM_CALLS=true`, every LLM-backed route above returns a labeled stub instead — unset it to verify real generation.

## Developer guide

### Testing

```bash
uv sync --extra dev --extra gui --extra ingest       # gui/ingest needed too - several test modules
                                                     # import src.gui/src.ingestion, which import
                                                     # gradio/streamlit/pypdf/trafilatura at module
                                                     # level; --extra dev alone leaves those test
                                                     # files failing to collect
uv run pytest                                        # run the full suite
uv run pytest --cov=src --cov-report=term-missing    # with coverage
uv run ruff check .                                  # lint (config lives in pyproject.toml)
```

Unit tests live next to what they test conceptually (`tests/test_ingestion.py`, `tests/test_retrieval.py`, etc.); integration tests exercise the full ask-a-question loop against a small fixture corpus with the LLM mocked, so running the full `pytest` suite never burns free-tier API quota.

### `dev.py` — the track-by-track dev runner

For anything beyond `pytest` (live LLM spot-checks, the retrieval benchmark, RAGAS eval, a single track's tests in isolation), use `dev.py` instead of remembering individual module invocations:

```bash
cp .env.test.example .env.test   # one-time
uv run python dev.py             # always the same command - what runs is controlled by .env.test
```

`.env.test` is organized by this project's own tracks (B: ingestion, C: retrieval, D: generation, E: features, F: API/eval) — each has its own `TRACK_X_ENABLED` gate plus independent unit/integration/live-check toggles, e.g. flip on just `TRACK_C_ENABLED=true` + `TRACK_C_BENCHMARK=true` to run only the retrieval benchmark, or `TRACK_D_LLM=true` to make one real Groq/Gemini call and print the answer. `TEST_PROVIDER`/`TEST_RETRIEVAL` at the top override `.env`'s `GENERATION_PROVIDER`/`RETRIEVAL_STRATEGY` for that run only. Every flag defaults to `false`; nothing runs (and no quota is spent) until you turn something on. `.env.test` is gitignored, same as `.env`.

### Quota guardrail while iterating

Set `SKIP_LLM_CALLS=true` in `.env` while iterating on chunking/embedding/retrieval so `/ask`, `/quiz`, and `/flashcards` never call Groq/Gemini — `src/generation/llm_client.py` returns a clearly-labeled stub instead. Flip it back to `false` when you actually need a real generated answer.

## Adding corpus content (Track H)

The app only ever reads `data/processed/**/*.txt` (`load_documents()`'s default) — that's the real, uniform corpus, one clean `.txt` file per source. `data/raw/` holds the *original, unmodified* source material in whatever format it arrived in (`.pdf`, `.html`) and is gitignored — large, re-fetchable from the source URL, never read directly by the app.

**Folder layout (Track H, Concept 57).** Sources can be organized into topic/subtopic folders, e.g. `data/raw/saturn/facts.html`, `data/raw/saturn/moons.html`, `data/raw/galaxies/andromeda-star-formation.html`. Both converters mirror whatever folder structure `data/raw/` uses under `data/processed/` (same relative path, `.txt` extension). A document's id — the string used in retrieval citations and eval questions — is derived once, at load time, by `loader.py`'s `doc_id_from_path()`: **the outermost folder is always dropped as an organizational umbrella, and everything below it (plus the filename) is joined with hyphens.** So `data/raw/planets/saturn/facts.html` → id `saturn-facts`; `data/raw/planets/saturn/moons/titan.html` → id `saturn-moons-titan`; a loose file directly in `data/raw/` with no folder → id is just its stem. One real limitation: ids are only guaranteed unique if folder names below the umbrella don't repeat across two *different* umbrellas — not a realistic risk at this corpus's size, but worth knowing.

Multiple raw files under the same folder are **not** automatically combined into one document — each stays its own citation-traceable source. If two files are genuinely fragments of the same page, combine them into one raw file before ingestion.

To add a new source:

```bash
uv sync --extra ingest   # installs pypdf + trafilatura, one-time

# 1. Save the original file into data/raw/, optionally inside a topic folder
# 2. Convert it into data/processed/ (recurses into subfolders automatically)
uv run python -m src.ingestion.convert_pdf   # every data/raw/**/*.pdf -> data/processed/**/*.txt
uv run python -m src.ingestion.convert_web   # every data/raw/**/*.html -> data/processed/**/*.txt

# 3. Rebuild the vector index so retrieval picks up the new content
uv run python -m src.ingestion.build_index
```

Add a row to `data/licenses.md` for the new source *before* committing it — every corpus entry needs its license tracked. Hand-written `.txt` with no separate "raw" form goes straight into `data/processed/` — there's nothing to convert.

**Renaming, moving, or removing a raw source is a manual two-step, not one.** Both converters only ever *write* `data/processed/*.txt` — they never delete stale output. Always delete the old `data/processed/{old-path}.txt` by hand as part of any rename/move/removal, then rebuild the index — otherwise you get an orphaned duplicate under two ids, which silently splits retrieval relevance and shows up as a real accuracy drop in `retrieval_benchmark.py`.

## License

MIT — see `LICENSE`. Note: the astronomy *content* ingested into `data/` may carry its own licenses; see `data/licenses.md` for source-by-source tracking.
