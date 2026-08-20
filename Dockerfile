# LightYear AI — Track F, Concept 41.
#
# python:3.12-slim, matching the dev environment pinned in .python-version
# (see docs/decisions.md - the Python 3.14->3.12 downgrade that fixed the
# RAGAS/asyncio incompatibility earlier this session). CPU-only throughout,
# so no CUDA/GPU base image complexity.
#
# Two things are deliberately baked into the image at build time rather
# than fetched/built at container start, since Render's free tier has no
# persistent disk - a cold start would otherwise redo this work (or fail)
# on every deploy:
#   1. The sentence-transformers embedding model (~80MB download).
#   2. The real data/chroma_db/ vector index, built from the small, fixed
#      data/raw/ corpus via src/ingestion/build_index.py (Concept 41).
# data/flashcards.db (user-generated flashcard/SM-2 state) is NOT baked in
# and will NOT persist across container restarts on the free tier - an
# accepted limitation, not an oversight; a paid tier with a mounted disk
# would change this. See docs/decisions.md.
#
# One image, three run modes (docker-entrypoint.sh dispatches on CMD's
# first arg: api|streamlit|gradio) - docker-compose.yml's api/streamlit/
# gradio services all build from this same Dockerfile rather than each
# needing its own. Accepted tradeoff: the `gui` extra (streamlit + gradio)
# is installed even for the Render-deployed api-only image, which never
# uses it - simpler than a second Dockerfile/build target just to keep the
# production image a few MB smaller, not worth the duplication at this
# project's scale. See docs/decisions.md.

FROM python:3.12-slim

# uv's own recommended Docker pattern: copy the prebuilt binary rather than
# pip-installing it as a Python package. Using `latest` rather than pinning
# a specific uv version - avoids a version mismatch against whatever
# generated the committed uv.lock locally; pin this if that ever bites.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Dependency files first, app code after - so a code-only change doesn't
# invalidate the (slow) dependency-install layer's Docker cache. LICENSE
# and README.md must come along too: pyproject.toml's license = { file =
# "LICENSE" } and readme = "README.md" fields point at real files hatchling
# validates exist when `uv sync` builds this project's own local package -
# found via a live build failure (OSError: License file does not exist),
# not guessed.
COPY pyproject.toml uv.lock LICENSE README.md ./
RUN uv sync --frozen --no-dev --extra gui

COPY . .
RUN chmod +x docker-entrypoint.sh

# Pre-warm the embedding model into the image's layer cache (first call
# would otherwise download it on the container's first real request).
RUN uv run python -c "from src.retrieval.embedder import get_model; get_model()"

# Bake the real corpus index (data/raw/*.txt, already committed content)
# into the image - see the module-level comment above for why.
RUN uv run python -m src.ingestion.build_index

EXPOSE 8000 8501 7860

# JSON-array ENTRYPOINT (not shell-form CMD) pointing at a small script
# that itself uses `exec` - satisfies Docker's own JSONArgsRecommended
# lint check while still correctly forwarding SIGTERM to the real process
# (see docker-entrypoint.sh for why $PORT expansion still needed a shell
# step). CMD's single arg selects the mode (api|streamlit|gradio) -
# defaults to "api" so a bare `docker run`/Render's own deploy (which
# doesn't know about the other modes) behaves exactly as before.
ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["api"]
