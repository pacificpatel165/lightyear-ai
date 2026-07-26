# Learning Log

Dated notes: what you learned, what confused you, what you'd do differently. Write an entry every session — it's more useful in three months than it feels right now.

## Format

### YYYY-MM-DD
**Did:** what you worked on.
**Learned:** the actual concept/skill gained.
**Confused by / open question:** anything unresolved.
**Next:** what you'll tackle next session.

---

### 2026-07-26
**Did:** Set up repo scaffold (README, .gitignore, requirements, CLAUDE.md, docs structure), defined the free-tier stack and hardware constraints.
**Learned:** Gemini free-tier quotas are per model and per call, not per "question" — Flash-Lite (15 RPM/1,000 per day) has far more headroom than Pro (5 RPM/100 per day), which explains why an earlier project ran out fast.
**Confused by / open question:** none yet — haven't written any pipeline code.
**Next:** Phase 0 — write real evaluation questions in `docs/eval-questions.md`, pick the initial content source (small astronomy corpus).
