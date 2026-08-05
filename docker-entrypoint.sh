#!/bin/sh
# Concept 41 - `exec` replaces this shell process with uvicorn instead of
# running it as a child, so uvicorn becomes PID 1 and receives SIGTERM
# directly from Docker/Render for a clean shutdown, rather than the shell
# absorbing it and the container waiting out the full grace period before
# a hard SIGKILL. A shell script is still needed (not a plain JSON-array
# CMD) purely so ${PORT:-8000} actually expands - Render assigns PORT
# dynamically at runtime, it can't be baked in at build time.
set -e
exec uv run uvicorn src.api.main:app --host 0.0.0.0 --port "${PORT:-8000}"
