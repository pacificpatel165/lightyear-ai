# Evaluation Questions

The fixed set of questions used to judge retrieval and generation quality throughout the project. Every change to chunking, retrieval, or prompting should be checked against these before/after — don't judge quality from a single example.

This first batch (Track S, Concept 8) covered the 5-document spike corpus (`src/ingestion/sample_data.py`) plus one out-of-scope check. Grown for Track H, Concept 55/56 once the corpus became 15 real documents, then revised again for Concept 57 once `galaxies-hubble-focus.pdf` was retired (see `docs/decisions.md` for the full corpus history) and replaced by four smaller, real, topic-scoped `galaxies-*` sources. Two corrections worth knowing: (1) the original out-of-scope check (Andromeda's distance) stopped being out-of-scope once `galaxies-hubble-focus.pdf` was added, so it moved into the main table and a genuinely-uncovered topic replaced it; (2) question #13's expected source doc changed from the now-retired `galaxies-hubble-focus` to `galaxies-andromeda-star-formation`, which states the same fact.

## Questions

| # | Question | Expected answer / key facts | Difficulty | Source doc |
|---|----------|------------------------------|------------|-------|
| 1 | How far is Proxima Centauri from Earth? | ~4.24 light-years | Easy | proxima-centauri |
| 2 | What is a light-year actually measuring — time or distance? | Distance: the distance light travels in one year (~9.46 trillion km), not a unit of time | Easy | light-year |
| 3 | What type of star is the Sun? | G-type main-sequence star ("yellow dwarf") | Easy | the-sun |
| 4 | What causes the Moon's phases? | The changing angle between the Sun, Earth, and Moon as the Moon orbits — explicitly *not* Earth's shadow | Medium (common misconception to avoid) | moon-phases |
| 5 | How long is a day on Mars compared to Earth? | A "sol" is about 24 hours 37 minutes — close to but slightly longer than an Earth day | Medium | mars-basics |
| 6 | Which spacecraft have visited Saturn? | Pioneer 11 (1979 flyby), Voyager 1 and 2 (1980/1981 flybys), Cassini (orbited 2004-2017) | Medium | saturn-exploration |
| 7 | How do scientists detect a black hole if it doesn't give off light? | Indirectly — accretion disks of hot gas, gravitational lensing, and the orbits of nearby stars around an unseen mass | Medium | black-holes |
| 8 | How do scientists mainly find exoplanets? | Indirect methods — the transit method (dip in starlight as a planet crosses in front) and the wobble/radial-velocity method | Medium | exoplanets |
| 9 | How long is one day on Saturn? | About 10.7 hours — the second-shortest day of any planet in the solar system | Medium | saturn-facts |
| 10 | About how many confirmed moons does Saturn have? | The source itself is inconsistent (293 as of August 2026 in the intro text, 274 in a table caption elsewhere in the same document) — accept either, the point is "far more than any other planet," not the exact count | Medium (source has an internal inconsistency — worth knowing, not hiding) | saturn-moons |
| 11 | Where in the Milky Way is our solar system located? | In the Orion Arm (Orion Spur), a small partial arm between the Sagittarius and Perseus arms | Medium | solar-system-exploration |
| 12 | How long does it take the Milky Way to complete one full rotation? | Two real sources genuinely disagree: `galaxies-milky-way-esa` says ~200 million years, `galaxies-basics` says ~240 million years. Accept either figure and either source as a pass — this is a real corpus-level ambiguity (different real astronomical estimates), not a retrieval bug, so a run that surfaces `galaxies-basics` instead of `galaxies-milky-way-esa` (or vice versa) should not be read as a failure. `retrieval_benchmark.py`'s single-expected-doc check can't represent "either is correct," so its strict PASS/FAIL on this question specifically should be read with that caveat in mind. | Medium (source disagreement, not a scoring bug) | galaxies-milky-way-esa *or* galaxies-basics |
| 13 | How far is the Andromeda galaxy from Earth? | About 2.5 million light-years | Medium | galaxies-andromeda-star-formation |
| 15 | How did the Milky Way's earliest large merger with another galaxy get discovered? | Hubble analyzed globular clusters (immense old star clusters) for age and metal content, finding a population older than the known Gaia-Sausage-Enceladus merger but younger than native Milky Way stars — evidence of an even earlier merger, with a dwarf galaxy the researchers named LKH | Medium | galaxies-milky-way-nasa |

## Out-of-scope check

Questions the corpus should *not* be able to answer — the system should say it doesn't know rather than guessing or falling back on the model's own training knowledge:

| # | Question | Expected behavior |
|---|----------|--------------------|
| 14 | What is a neutron star? | Should decline to answer — neutron stars aren't covered anywhere in the corpus (confirmed via grep across `data/processed/`), even though `black-holes.txt` covers the adjacent topic of black holes and a plain LLM would happily answer this from training data alone |

## How to run these (Track S spike)

```bash
uv run python -m src.generation.spike_generate "How far is Proxima Centauri from Earth?"
uv run python -m src.generation.spike_generate "What is a light-year actually measuring — time or distance?"
uv run python -m src.generation.spike_generate "What type of star is the Sun?"
uv run python -m src.generation.spike_generate "What causes the Moon's phases?"
uv run python -m src.generation.spike_generate "How long is a day on Mars compared to Earth?"
uv run python -m src.generation.spike_generate "Which spacecraft have visited Saturn?"
uv run python -m src.generation.spike_generate "How do scientists detect a black hole if it doesn't give off light?"
uv run python -m src.generation.spike_generate "How do scientists mainly find exoplanets?"
uv run python -m src.generation.spike_generate "How long is one day on Saturn?"
uv run python -m src.generation.spike_generate "About how many confirmed moons does Saturn have?"
uv run python -m src.generation.spike_generate "Where in the Milky Way is our solar system located?"
uv run python -m src.generation.spike_generate "How long does it take the Milky Way to complete one full rotation?"
uv run python -m src.generation.spike_generate "How far is the Andromeda galaxy from Earth?"
uv run python -m src.generation.spike_generate "How did the Milky Way's earliest large merger with another galaxy get discovered?"
uv run python -m src.generation.spike_generate "What is a neutron star?"
```

For each, check: is the fact correct, does it match the source doc (not just "sounds right"), and does it carry a `[chunk-id]` citation? For #12, either real source/figure counts as a pass — see the note in the table above. For #14 specifically, check that it declines rather than answering from general knowledge.
