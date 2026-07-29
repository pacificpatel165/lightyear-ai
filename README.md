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
├── data/           # raw and processed astronomy content
├── src/
│   ├── ingestion/  # scraping, cleaning, chunking
│   ├── retrieval/  # embeddings, vector store, hybrid search, reranking
│   ├── generation/ # prompts, LLM calls, citations
│   ├── features/   # quizzes, flashcards, recommendations
│   └── api/        # FastAPI app
├── evals/          # RAGAS runs, analysis notebooks
├── tests/          # pytest: unit tests per module + integration tests for the full RAG loop
└── notebooks/      # scratch experiments only
```

## Setup

```bash
# clone
git clone git@github.com:pacificpatel165/lightyear-ai.git
cd lightyear-ai

# create environment (uv, recommended)
uv sync --extra dev

# — or with plain venv/pip —
python3.11 -m venv .venv
source .venv/bin/activate      # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"        # or: pip install -r requirements.txt

# configure API keys
cp .env.example .env
# then fill in GEMINI_API_KEY (and optionally GROQ_API_KEY) in .env
```

`pyproject.toml` is the source of truth for dependencies and tool config (pytest, ruff); `requirements.txt` is kept as a plain-pip fallback and should be regenerated (`uv export --format requirements-txt > requirements.txt` or `pip freeze > requirements.txt`) whenever `pyproject.toml` dependencies change.

## Testing

Unit tests live next to what they test conceptually (`tests/test_ingestion.py`, `tests/test_retrieval.py`, etc.); integration tests exercise the full ask-a-question loop against a small fixture corpus with the LLM mocked, so running the suite doesn't burn free-tier API quota.

```bash
pytest                 # run the full suite
pytest --cov=src       # with coverage
```

## Running

Not yet implemented — this section will be filled in once the first ingestion/retrieval/generation scripts land (see `docs/architecture.md`, Phase 1-3).

## License

MIT — see `LICENSE`. Note: the astronomy *content* ingested into `data/` may carry its own licenses; see `data/licenses.md` for source-by-source tracking.
