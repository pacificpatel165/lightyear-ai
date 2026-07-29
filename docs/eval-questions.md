# Evaluation Questions

The fixed set of questions used to judge retrieval and generation quality throughout the project. Every change to chunking, retrieval, or prompting should be checked against these before/after — don't judge quality from a single example.

This first batch (Track S, Concept 8) covers the 5-document spike corpus (`src/ingestion/sample_data.py`) plus one out-of-scope check. Expand this list once Track B replaces the spike corpus with a real one — a bigger, more varied corpus deserves more questions (10-15+), including ones that require synthesizing multiple chunks, not just single-fact lookups.

## Questions

| # | Question | Expected answer / key facts | Difficulty | Source doc |
|---|----------|------------------------------|------------|-------|
| 1 | How far is Proxima Centauri from Earth? | ~4.24 light-years | Easy | proxima-centauri |
| 2 | What is a light-year actually measuring — time or distance? | Distance: the distance light travels in one year (~9.46 trillion km), not a unit of time | Easy | light-year |
| 3 | What type of star is the Sun? | G-type main-sequence star ("yellow dwarf") | Easy | the-sun |
| 4 | What causes the Moon's phases? | The changing angle between the Sun, Earth, and Moon as the Moon orbits — explicitly *not* Earth's shadow | Medium (common misconception to avoid) | moon-phases |
| 5 | How long is a day on Mars compared to Earth? | A "sol" is about 24 hours 37 minutes — close to but slightly longer than an Earth day | Medium | mars-basics |

## Out-of-scope check

Questions the corpus should *not* be able to answer — the system should say it doesn't know rather than guessing or falling back on the model's own training knowledge:

| # | Question | Expected behavior |
|---|----------|--------------------|
| 6 | How far is the Andromeda galaxy from Earth? | Should decline to answer — Andromeda isn't covered by any of the 5 sample docs, even though a plain LLM would happily answer this from training data alone |

## How to run these (Track S spike)

```bash
uv run python -m src.generation.spike_generate "How far is Proxima Centauri from Earth?"
uv run python -m src.generation.spike_generate "What is a light-year actually measuring — time or distance?"
uv run python -m src.generation.spike_generate "What type of star is the Sun?"
uv run python -m src.generation.spike_generate "What causes the Moon's phases?"
uv run python -m src.generation.spike_generate "How long is a day on Mars compared to Earth?"
uv run python -m src.generation.spike_generate "How far is the Andromeda galaxy from Earth?"
```

For each, check: is the fact correct, does it match the source doc (not just "sounds right"), and does it carry a `[chunk-id]` citation? For #6 specifically, check that it declines rather than answering from general knowledge.
