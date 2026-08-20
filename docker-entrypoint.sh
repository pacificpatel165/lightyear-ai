#!/bin/sh
# Concept 41, extended for Docker Compose's streamlit/gradio services -
# `exec` replaces this shell process with the real server process instead
# of running it as a child, so that process becomes PID 1 and receives
# SIGTERM directly from Docker/Render for a clean shutdown, rather than the
# shell absorbing it and the container waiting out the full grace period
# before a hard SIGKILL. A shell script is still needed (not a plain
# JSON-array CMD) purely so ${PORT:-8000} actually expands - Render assigns
# PORT dynamically at runtime, it can't be baked in at build time.
#
# Mode dispatch on $1 (the Dockerfile's CMD, overridden per-service in
# docker-compose.yml) - one image serves all three run modes rather than
# needing a separate Dockerfile per GUI.
set -e

MODE="${1:-api}"

case "$MODE" in
  api)
    # UVICORN_RELOAD is set by docker-compose.override.yml (local dev
    # only, never by Render) - ${VAR:+--reload} expands to --reload only
    # when UVICORN_RELOAD is set to anything non-empty.
    exec uv run uvicorn src.api.main:app --host 0.0.0.0 --port "${PORT:-8000}" ${UVICORN_RELOAD:+--reload}
    ;;
  streamlit)
    exec uv run streamlit run src/gui/streamlit_app.py \
      --server.address 0.0.0.0 --server.port "${PORT:-8501}"
    ;;
  gradio)
    # gradio_app.py itself reads GRADIO_SERVER_NAME/GRADIO_SHARE from the
    # environment (docker-compose.yml sets GRADIO_SERVER_NAME=0.0.0.0) -
    # nothing mode-specific to pass on the command line here.
    exec uv run python -m src.gui.gradio_app
    ;;
  *)
    echo "docker-entrypoint.sh: unknown mode '${MODE}' (expected api|streamlit|gradio)" >&2
    exit 1
    ;;
esac
