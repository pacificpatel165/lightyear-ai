# Concept Docs — One-Page Visual Summaries

A one-page, sketchnote-style visual summary for select concepts in `docs/learning-plan.md` — the ones dense enough to benefit from a picture instead of more prose (RAG flow, chunking tradeoffs, hybrid search, RAGAS metrics, the deployment pipeline). Not every one of the 45 concepts needs one; reach for this when a concept is genuinely easier to hold in your head as a diagram.

## How it's made

Each doc is a single self-contained HTML file (`NN-slug.html`) — no build step, no server, no bash required to produce it:

1. Copy `_template.html` and fill in the sections (flow steps, key points box, remember box, bottom line).
2. Open the file directly in any browser.
3. Print → Save as PDF (or just keep it as HTML — both work, the HTML actually renders more crisply since fonts/colors stay live).

That's the whole pipeline. No conversion library, no headless browser script — the browser's print engine does the HTML→PDF rendering for you, faithfully, for free.

## Style guide (baked into `_template.html`)

- **Font:** Kalam (Google Fonts) for the hand-drawn feel, loaded via a `<link>` tag — works offline once cached, degrades gracefully to a sans fallback if not.
- **Palette:** blue = flow/process, green = benefits, amber = warnings/remember, purple = summary/bottom line — kept consistent across docs so the color coding becomes second nature.
- **Layout:** boxes get a slight `rotate()` and dashed border for the hand-drawn feel; keep each doc to one printed page — if content doesn't fit, cut detail rather than shrinking font past readability.
- **Icons:** plain emoji — no asset pipeline, renders identically everywhere.

## Naming

`docs/concepts/NN-slug.html`, where `NN` matches the concept number in `docs/learning-plan.md` (e.g. `01-rag-basics.html` for Concept 1).

## If you get bash access back in a session

Once the sandbox's bash tool is working again, this can be automated further — e.g. a small Playwright script that walks every `docs/concepts/*.html` and exports a matching `.pdf` in one go, instead of printing each by hand. Not necessary now; the manual print works fine for the handful of docs this project will actually produce.
