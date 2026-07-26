# LightYear AI — Roadmap: Architecture, Learning Path, and Working with Claude

**Project:** LightYear AI (repo: `pacificpatel165/lightyear-ai`) — Building a Production-Ready RAG-Based AI Assistant for Astronomy
**Goal:** A scalable RAG system that understands astronomy questions in natural language, retrieves relevant knowledge, generates accurate/explainable answers, and supports quizzes, flashcards, and learning recommendations.

---

## 1. Architecture Roadmap

Think of this as five layers you build up in order. Each phase produces something runnable before you add the next layer of complexity.

### Phase 0 — Define scope and success criteria (1 week)
Decide what "astronomy knowledge" means for v1: textbooks, NASA/ESA public datasets, Wikipedia astronomy articles, arXiv abstracts, or a curated corpus. Decide what "explainable" means (cited sources, confidence scores, retrieved passages shown to the user). Write down 10-15 evaluation questions you'll use throughout the project to check quality.

### Phase 1 — Data pipeline and knowledge base (2-3 weeks)
- Source and license-check astronomy content (NASA APIs, ESA, Wikipedia dumps, public domain textbooks, arXiv).
- Build ingestion scripts: clean, deduplicate, and chunk documents (fixed-size, semantic, or hierarchical chunking).
- Generate embeddings and store them in a vector database.
- Add metadata (topic, source, difficulty level, date) for filtering later.

**Tools:** LlamaIndex (best for document-heavy, hierarchical chunking, PDF/text parsing) or LangChain (best if you want more agentic flexibility later). Vector DB: Qdrant (self-hosted, free, scales well) or Pinecone (managed, fastest to get running, has a paid tier). Chroma is a fine lightweight choice for local prototyping before you commit to either.

### Phase 2 — Retrieval layer (2 weeks)
- Implement hybrid search (BM25 keyword + vector similarity) — pure vector search alone often misses exact terms like "Kepler-452b."
- Add a reranker (e.g., Cohere Rerank) to reorder retrieved chunks by relevance before they hit the LLM.
- Tune chunk size, overlap, and top-k retrieval count against your Phase 0 evaluation questions.

### Phase 3 — Generation layer (2 weeks)
- Prompt engineering: system prompt that instructs the model to answer only from retrieved context, cite sources, and say "I don't know" when retrieval is weak.
- Add citation formatting so answers reference the specific passage/source used.
- Handle multi-turn conversation (session memory) so follow-up questions work.

### Phase 4 — Educational features (2-3 weeks)
- Quiz generation: prompt the LLM to generate multiple-choice/short-answer questions from a retrieved passage.
- Flashcards: extract key term/definition pairs from content, store as spaced-repetition-ready cards.
- Learning recommendations: track what topics a user has asked about and suggest related, slightly harder topics next (simple rule-based logic is fine for v1; don't over-engineer this).

### Phase 5 — Productionization (2-4 weeks)
- Wrap the pipeline in an API (FastAPI is the standard choice).
- Add an evaluation harness — RAGAS is the standard open-source tool for measuring faithfulness, answer relevance, and context precision.
- Add logging/observability (what was retrieved, what was generated, latency).
- Add guardrails: rate limiting, input sanitization, cost tracking on LLM calls.
- Deploy (containerize with Docker; host on a simple VM, Render, Fly.io, or similar to start — no need for Kubernetes at this scale).
- Build a minimal frontend (Streamlit or Gradio for a fast MVP; React later if you want a polished product).

### Suggested production stack (2026 defaults)
Orchestration: LangChain or LlamaIndex. Vector store: Qdrant (self-hosted/free) or Pinecone (managed). Reranking: Cohere Rerank. Evaluation: RAGAS. API: FastAPI. This combination covers the large majority of production RAG needs without over-engineering.

---

## 2. Learning Roadmap (what to study, in order)

You don't need to master everything before starting — learn each layer just before you build it. Roughly 10-14 weeks part-time.

**Weeks 1-2 — Foundations.** Python refresher if needed. What embeddings are and how similarity search works. Read the LlamaIndex and LangChain "concepts" docs (not tutorials yet) to understand the vocabulary: chunking, retriever, index, vector store.

**Weeks 3-4 — Build a toy RAG.** Follow one end-to-end LlamaIndex or LangChain quickstart on a small set of your own documents (start with 20-30 astronomy articles). Get a working "ask a question, get an answer with a source" loop before anything else. This is the single most important milestone — everything after is refinement.

**Weeks 5-6 — Retrieval quality.** Learn hybrid search (BM25 + vector), chunking strategies, and reranking. Learn to write a small evaluation set and actually measure whether changes help or hurt (this habit will save you weeks of guessing later).

**Weeks 7-8 — Prompting and generation.** Learn prompt patterns for grounded/citation-based answers, handling "not found in context," and multi-turn memory. Read Anthropic's prompt engineering guide (docs.claude.com) since you'll likely use Claude as the generation model.

**Weeks 9-10 — Application features.** Build quiz/flashcard generation as structured-output prompting (ask the model to return JSON, validate it). Learn basic spaced-repetition logic (SM-2 algorithm is the classic reference if you want flashcards to actually schedule reviews).

**Weeks 11-12 — Evaluation and production.** Learn RAGAS metrics. Learn FastAPI basics if unfamiliar. Learn Docker basics for packaging.

**Weeks 13-14 — Polish and deploy.** Frontend, deployment, logging, cost monitoring.

**How to learn each topic:** for each concept, do it in this order — read the official docs' concept page, follow one quickstart, then rebuild it from scratch on your own astronomy data without copying the tutorial. The third step is where the actual learning happens.

---

## 3. How to Use Claude for This Project

### Which model
- **Claude Sonnet 5** — use this as your default. It's the current sweet spot for coding-agent work (multi-file edits, running tests, iterating on retrieval/generation code) and is fast and cost-effective for the bulk of this project.
- **Claude Opus 5** — reach for this on the hard, ambiguous decisions: designing the overall architecture, debugging a subtle retrieval-quality issue, or planning the evaluation strategy where a wrong call is expensive to unwind. Use it sparingly — for planning and hard debugging, not routine coding.
- **Claude Haiku 4.5** — useful later for cheap, high-volume tasks inside your own app (e.g., classifying a user's question topic, generating simple quiz distractors) if you want to keep inference costs down once you're running your own pipeline.

### Which product/interface
- **Claude Code** (terminal tool) is the best fit for the actual engineering — building the ingestion scripts, retrieval pipeline, API, and tests. It can read your repo, run your code, and iterate against real errors, which matters a lot for RAG work since you'll be constantly tuning chunking/retrieval parameters against real output.
- **Cowork** (what you're using now) is well suited to the planning, research, and documentation side: drafting architecture docs like this one, researching astronomy data sources, writing learning notes, building spreadsheets to track your evaluation results, or drafting quiz/flashcard content banks.
- Practical split: use Cowork to research, plan, and organize; use Claude Code to write and iterate on the actual codebase once you're in the build phase of each project phase above.

### How to work with Claude effectively on this project
Give Claude the actual evaluation questions from Phase 0 whenever you ask it to change chunking, retrieval, or prompting — "does this get the right answer to these 10 questions" is a much better check than eyeballing one example. Ask Claude to write small test scripts alongside pipeline code rather than just the pipeline itself, since RAG bugs are usually silent (wrong retrieval, not a crash). When debugging retrieval quality, paste in the actual retrieved chunks and ask Claude to reason about why they were or weren't relevant, rather than describing the symptom abstractly.

---

## 4. How to Organize Your Learning and Project Folder

A structure that keeps notes, experiments, and production code separate so the project doesn't turn into a junk drawer:

```
lightyear-ai/
├── docs/
│   ├── architecture.md          # this roadmap, updated as decisions are made
│   ├── learning-log.md          # dated notes: what you learned, what confused you
│   ├── decisions.md             # ADRs: "chose Qdrant over Pinecone because X"
│   └── eval-questions.md        # your Phase 0 evaluation question set
├── data/
│   ├── raw/                     # original sourced astronomy content
│   ├── processed/                # cleaned/chunked documents
│   └── licenses.md               # track source + license for every dataset
├── src/
│   ├── ingestion/                # scraping, cleaning, chunking scripts
│   ├── retrieval/                # embedding, vector store, hybrid search, reranking
│   ├── generation/                # prompts, LLM calls, citation formatting
│   ├── features/                 # quiz generation, flashcards, recommendations
│   └── api/                      # FastAPI app
├── evals/
│   ├── ragas_runs/                # dated evaluation results (keep every run, don't overwrite)
│   └── notebooks/                 # exploratory analysis of retrieval quality
├── tests/
├── notebooks/                     # scratch experiments, not production code
└── README.md
```

Two habits worth keeping from day one: log every evaluation run with a date and what changed (even a plain markdown table in `evals/ragas_runs/` beats trying to remember later), and keep a running `decisions.md` — one paragraph per major choice (vector DB, chunking strategy, reranker) explaining why, so you're not re-litigating decisions three months in.

---

## 5. Free-Tier Version: Hardware Reality Check and $0 Stack

### Your laptop's real capability (24GB RAM, Radeon 820M/512MB, Ryzen AI 5 330, 1TB storage)

- **RAM (24GB):** Not a bottleneck at all. Enough for the full ingestion/embedding/vector-store pipeline and even for running small local LLMs.
- **Storage (1TB):** Not a bottleneck. Datasets, embeddings, and model weights are small relative to this.
- **GPU (Radeon 820M, ~512MB usable):** This is an integrated GPU with essentially no usable VRAM for LLM work. Treat this machine as **CPU-only** for AI workloads — there isn't enough graphics memory to GPU-accelerate even a small quantized model at a useful speed.
- **CPU (Ryzen AI 5 330):** A modern, efficient chip, and "Ryzen AI" means it has an NPU on paper — but mainstream local-LLM tools (Ollama, llama.cpp) don't yet meaningfully use that NPU. Your real compute is the CPU cores.
- **Bottom line:** You can run local embedding models comfortably (CPU handles these well, they're small) and small quantized LLMs (1-3B parameters, e.g. via Ollama) for pipeline development and offline iteration, but they'll be noticeably slower and lower-quality than a cloud model. Don't try to run a 7B+ model locally expecting good speed — it'll technically run but crawl. Use local small models to develop and debug your pipeline for free with no rate limits, then swap in a free cloud API for actual answer quality.

### $0/month stack

| Layer | Free choice | Why |
|---|---|---|
| Embeddings | `sentence-transformers` (all-MiniLM-L6-v2 or bge-small-en), run locally | Free, small, runs fine on your CPU |
| Vector store (dev) | Chroma (embedded, in-process) | Zero setup, completely free, fine to hundreds of thousands of chunks |
| Vector store (hosted demo) | Qdrant Cloud free tier | 1GB RAM / 4GB disk, free forever, ~1M vectors at 768 dimensions |
| Generation LLM | Google Gemini API free tier — **use Flash-Lite, not Pro** | Flash-Lite: 15 RPM / 1,000 req/day. Flash: 10 RPM / 250/day. Pro: only 5 RPM / 100/day — this is almost certainly why your resume-assistant project ran out after 3-5 questions if it was calling Pro, or if each "question" triggered more than one API call (e.g. query rewrite + generation + a RAGAS eval call all count separately) |
| Generation backup | Groq free tier | Very fast, good for quick iteration/testing, separate quota from Gemini so it absorbs overflow |
| Reranking | `rank_bm25` hybrid fusion (skip paid reranker) | Free; add Cohere Rerank later only if you decide to pay |
| Evaluation | RAGAS (open source) | Free library, but its checks call an LLM, so it consumes your free-tier quota — budget for that |
| Backend | FastAPI, local dev + Render free Hobby tier for a public demo | Render's free tier needs no credit card (512MB RAM, cold starts after inactivity) |
| Frontend | Streamlit Community Cloud or Gradio | Free hosting for demo UIs |
| Local experimentation | Ollama running Llama 3.2 3B or Phi-3.5-mini | Free, offline, no rate limits — good for pipeline debugging, not final quality |
| Code hosting | GitHub free tier | Standard, free |

**Net cost if you stay within these limits: $0/month.** The tradeoffs are rate limits (fine for a personal/learning project, not for real traffic) and Render's cold starts on the free tier.

**Avoiding fast quota burn (the resume-assistant lesson):** free-tier quotas are per model and count every call, not every "question." A single RAG turn can easily be 2-4 API calls (query rewrite, generation, an eval check, a follow-up). Google also cut free-tier quotas 50-80% in December 2025 and can change them again without notice, so budget conservatively. Practical fixes: default to Flash-Lite (highest free RPM/RPD), cache embeddings and repeated queries locally so you're not re-calling the API for the same input while debugging, add a short delay/backoff between calls during testing, and fall back to Groq or a local Ollama model when you're just testing pipeline plumbing (chunking, retrieval ordering) rather than actually judging answer quality — save your Gemini quota for the runs where output quality is what you're checking.

---

## 6. Platform, Language, and Infrastructure

- **Language:** Python 3.11+ for everything — it's what every tool in this stack (LangChain/LlamaIndex, FastAPI, RAGAS, Ollama clients) is built for. You don't need a second language for this project.
- **OS setup:** Windows works, but install **WSL2** (Windows Subsystem for Linux) and do the actual development inside it. Most RAG/ML tooling, Docker, and tutorials assume Linux, and you'll hit far fewer dependency issues. Your laptop's specs are unaffected by this — WSL2 shares the same RAM/CPU.
- **Editor:** VS Code, with the Python extension and the Claude Code extension/CLI. This is the standard pairing for this kind of project.
- **Environment/dependency management:** `uv` (fast, modern) or plain `venv` + `pip`. Pin dependencies in a `requirements.txt` or `pyproject.toml` from day one.
- **Containers:** Docker Desktop (with WSL2 backend) — mainly for running Qdrant locally if you choose self-hosted over Chroma, and later for packaging your FastAPI app the same way you'd deploy it.
- **Version control:** Git + GitHub (free) — you've already got `pacificpatel165/lightyear-ai` set up, so commit after every working milestone, not just at the end of a phase.
- **Local model runner:** Ollama — simplest way to pull and run small quantized models (Llama 3.2 3B, Phi-3.5-mini, Qwen2.5 3B) for offline pipeline development.
- **Notebooks:** Jupyter (via VS Code's built-in notebook support) for the exploratory/evaluation-analysis work; keep production code out of notebooks.

This is the whole stack — no cloud account, GPU rental, or paid infrastructure required to build and run the full project locally.

---

## 7. Working with Claude on Your Codebase (Without Re-Attaching Files Every Time)

Attaching files manually each session is the web-chat workflow. For an actual coding project, use **Claude Code** (or Cowork with a connected folder) instead — both give Claude direct, standing access to your project directory, so it reads whatever files it needs on its own instead of you pasting them in.

**How it works in practice:**
- **Claude Code:** run it from inside your project folder (`cd lightyear-ai && claude`). It has read/write/search tools scoped to that directory and reads files on demand as it works — no attaching.
- **Cowork:** connect your project folder once (folder picker). After that, Claude reads and edits files in it directly across the conversation, the same way Claude Code does.
- **`CLAUDE.md` (persistent project memory):** create a `CLAUDE.md` file at the root of your repo. Claude Code automatically reads it at the start of every session, so it's the right place for things you'd otherwise re-explain each time: your architecture decisions, folder conventions, which vector DB/LLM you're using, coding style, and known gotchas. You can bootstrap this automatically — the `init` skill/command generates a first-pass `CLAUDE.md` by scanning your existing codebase, which you then edit and keep up to date as the project evolves.
- **Keep it current:** update `CLAUDE.md` whenever you make an architectural decision (e.g., "switched from Chroma to Qdrant because…") — this is the same file as the `decisions.md` habit from Section 4, and you can genuinely just point Claude Code at `docs/decisions.md` and `CLAUDE.md` together so it always has the "why" behind the code, not just the code itself.

Net effect: once the folder is connected and `CLAUDE.md` exists, you just describe what you want changed — Claude already has the context of your whole project without you re-sending anything.

### Where Claude fits without becoming a per-token cost
The Claude API itself is not free (Sonnet 5 is $3/$15 per million input/output tokens after its introductory pricing ends Sept 1, 2026; Haiku 4.5 is $1/$5; there's no permanent free API tier). To keep this project at $0, don't call the Claude API from inside your app's generation step — do the actual engineering (writing the ingestion/retrieval/API code, debugging, planning) in Claude Code or Cowork/claude.ai, which is covered by your existing access rather than metered per token. Reserve any paid Claude API usage for a small, optional final comparison — e.g. spending ~$5-10 in credits near the end to see how Sonnet 5's answer quality compares to Gemini Flash's, as a learning exercise, not as your production model.

---

## 8. Getting Started Checklist (Week 1)

Concrete steps to go from "repo exists" to "toy RAG loop working," in order:

1. **Clone locally and confirm environment.** `git clone git@github.com:pacificpatel165/lightyear-ai.git`, install WSL2 if not already, install Python 3.11+, `uv` (or venv), and VS Code with the Python extension.
2. **Scaffold the folder structure** from Section 4 (`docs/`, `data/`, `src/`, `evals/`, `tests/`, `notebooks/`). Commit this as your first commit.
3. **Bootstrap Claude Code in the repo.** Run `cd lightyear-ai && claude`, generate an initial `CLAUDE.md` (via the `init` command), and fill in the project goal, tech choices, and constraints (free-tier only, this hardware) so every future session starts with that context.
4. **Do Phase 0 for real.** Write `docs/eval-questions.md` with 10-15 concrete astronomy questions you'll judge quality against for the whole project. Decide your v1 content source — start small: 20-30 Wikipedia astronomy articles or NASA fact sheets, not a large corpus yet.
5. **Get API keys.** Sign up for the Gemini API (free, no credit card) and note the Flash-Lite model name; optionally get a Groq API key as backup. Store both in a `.env` file (add `.env` to `.gitignore` immediately, before your first real commit with keys).
6. **Build the ingestion script** (`src/ingestion/`): pull your 20-30 documents, clean/chunk them, generate embeddings with a local `sentence-transformers` model, and store them in Chroma.
7. **Build the retrieval + generation loop** (`src/retrieval/`, `src/generation/`): given a question, embed it, retrieve top-k chunks from Chroma, and call Gemini Flash-Lite with a prompt that instructs it to answer only from those chunks and cite sources.
8. **Test against your eval questions.** Run all 10-15 questions from `docs/eval-questions.md` through the loop and log results in `evals/ragas_runs/`. This is your working v1 — everything else in the roadmap builds on top of it.
9. **Commit and log.** Push to GitHub, and write your first entry in `docs/learning-log.md` describing what worked, what didn't, and what you'd change.

Once step 8 works end-to-end, you're through the hardest part (Weeks 3-4 of the learning roadmap) — move on to Phase 2 (retrieval quality) from there.

---

Sources:
- [15 Best Open-Source RAG Frameworks in 2026](https://www.firecrawl.dev/blog/best-open-source-rag-frameworks)
- [Best RAG Tools and Vector Databases in 2026 | Awesome Agents](https://awesomeagents.ai/tools/best-ai-rag-tools-2026/)
- [LangChain vs LlamaIndex: 2026 RAG Framework Guide](https://internative.net/insights/blog/langchain-vs-llamaindex-2026-rag-decision-guide)
- [Claude Sonnet 5 vs Sonnet 4.6 vs Opus 4.8: Agentic Coding Benchmarks](https://www.marktechpost.com/2026/07/13/anthropic-claude-sonnet-5-vs-sonnet-4-6-vs-opus-4-8-agentic-coding-benchmarks-api-pricing-and-cost-performance-tradeoffs-compared/)
- [Introducing Claude Sonnet 5 — Anthropic](https://www.anthropic.com/news/claude-sonnet-5)
- [Anthropic Claude API Pricing In 2026](https://www.cloudzero.com/blog/claude-api-pricing/)
- [Qdrant Cloud Pricing 2026: Free Tier to Self-Hosted](https://ranksquire.com/2026/04/19/qdrant-cloud-pricing-2026/)
- [Free LLM API in 2026: 13 Options Ranked and Compared](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/)
- [Platforms with a real free tier for developers in 2026](https://render.com/articles/platforms-with-a-real-free-tier-for-developers-in-2026)
- [Gemini API Free Tier Complete Guide: Rate Limits 2026](https://www.aifreeapi.com/en/posts/gemini-api-free-tier-complete-guide)