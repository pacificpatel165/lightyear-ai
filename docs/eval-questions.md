# Evaluation Questions

The fixed set of questions used to judge retrieval and generation quality throughout the project. Every change to chunking, retrieval, or prompting should be checked against these before/after — don't judge quality from a single example.

Fill in 10-15 real questions here before starting Phase 1. Mix easy factual questions with harder ones that require synthesizing multiple facts, and include at least one question your corpus should *not* be able to answer (to test that the system says "I don't know" instead of hallucinating).

## Template

| # | Question | Expected answer / key facts | Difficulty | Notes |
|---|----------|------------------------------|------------|-------|
| 1 | e.g. What is the closest star to Earth other than the Sun? | Proxima Centauri | Easy | |
| 2 | | | | |
| 3 | | | | |

## Out-of-scope check

At least one question the corpus should *not* contain an answer for, to confirm the system says "I don't know" rather than hallucinating:

- e.g. "What is the exact population of aliens on Kepler-452b?" → should decline to answer.
