# Decisions Log

One entry per nontrivial architectural choice — what was decided and why. Keeps you from re-litigating the same decision months later.

## Format

### YYYY-MM-DD — Short title
**Decision:** what was chosen.
**Why:** the reasoning, alternatives considered, tradeoffs accepted.

---

### 2026-07-26 — Free-tier stack for v1
**Decision:** Local sentence-transformers embeddings + Chroma (dev) → Qdrant Cloud free tier (hosted demo) for vectors; Google Gemini API free tier (Flash-Lite model) for generation, Groq as backup; RAGAS for eval; FastAPI + Render free tier for deployment.
**Why:** Dev laptop has no usable GPU (CPU-only for AI work), and the goal is to keep the whole project at $0/month. Flash-Lite specifically chosen over Flash/Pro because it has the highest free-tier rate limits (15 RPM / 1,000 req/day vs Pro's 5 RPM / 100/day), after an earlier project on Gemini Pro exhausted its quota in 3-5 questions.
