#!/usr/bin/env python3
"""
Convenience launcher - starts the API and, optionally, one or both GUIs,
together, one Ctrl+C stops everything. Project tooling, not a numbered
concept - same category as dev.py, but for actually running the app
rather than running tests/spikes against it.

Two GUIs, pick either/both:
    --streamlit   Streamlit admin console (src/gui/streamlit_app.py, Track
                  G) - sidebar navigation across five views (Quiz,
                  Flashcards, Review, Recommendations, Stats). Lightweight,
                  local-only by convention.
    --gradio      Gradio single-page app (src/gui/gradio_app.py, Track I) -
                  one dense page (login, then a tab per API route,
                  including /ask as a chat), designed to also work over a
                  public share=True tunnel. See README's "Running" section
                  for a fuller comparison.

Default backend is local uvicorn (fast, --reload works). --docker runs the
same three processes as real Docker Compose services instead (api always;
streamlit/gradio are Compose *profiles*, only started if their flag is
also passed) - closer to what Render actually runs for the API, and a
genuine multi-container smoke test for the GUIs. docker-compose.yml has no
profile on `api`, so `docker compose up` alone (without this script)
already starts just the API - --streamlit/--gradio here just add
`--profile streamlit`/`--profile gradio` to that same command.

Compose only builds on the very first `up` (or whenever you pass --build)
- it does NOT rebuild on every run, unlike a bare `docker build && docker
run`, which re-validates every layer (mostly cache hits, but not free)
every single time. Pass --build after you've actually changed code or
dependencies; leave it off otherwise. docker-compose.override.yml (loaded
automatically, no flag here for it) bind-mounts src/ so day-to-day code
edits show up without even needing --build - see docker-compose.yml's own
comments for how to opt out and test the real, fully-baked image instead.

Usage:
    uv run python run_local.py                       # uvicorn only (default)
    uv run python run_local.py --streamlit            # uvicorn + Streamlit
    uv run python run_local.py --gradio               # uvicorn + Gradio
    uv run python run_local.py --streamlit --gradio   # uvicorn + both GUIs
    uv run python run_local.py --docker               # docker compose up, API only
    uv run python run_local.py --docker --build       # force a rebuild first
    uv run python run_local.py --docker --streamlit   # docker compose, API + Streamlit
    uv run python run_local.py --docker --gradio      # docker compose, API + Gradio

Requires: uv sync --extra dev --extra gui (gui extra covers both Streamlit
and Gradio - see pyproject.toml). --docker only needs Docker itself; the
image already has the gui extra baked in (see Dockerfile).
"""

from __future__ import annotations

import argparse
import subprocess
import sys


def _parse_args() -> argparse.Namespace:
    # RawDescriptionHelpFormatter - without it, argparse re-wraps the
    # docstring's deliberate line breaks/blank lines/usage examples into
    # one run-on paragraph (found by actually running `--help`, not guessed).
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--docker",
        action="store_true",
        help="Run everything as Docker Compose services instead of local processes "
        "(closer to what Render runs; a real multi-container smoke test for the GUIs).",
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="With --docker, force a rebuild (docker compose up --build). "
        "Ignored without --docker. Only needed after real code/dependency changes.",
    )
    parser.add_argument(
        "--streamlit",
        action="store_true",
        help="Also start the Streamlit GUI: sidebar-navigated admin console "
        "(Quiz/Flashcards/Review/Recommendations/Stats), local-only by convention.",
    )
    parser.add_argument(
        "--gradio",
        action="store_true",
        help="Also start the Gradio GUI: single-page app with a tab per API route "
        "(including /ask as a chat), designed to also work over a public share=True tunnel.",
    )
    return parser.parse_args()


def _start_uvicorn() -> subprocess.Popen:
    print("Starting API: local uvicorn (:8000, --reload)...")
    return subprocess.Popen([sys.executable, "-m", "uvicorn", "src.api.main:app", "--reload"])


def _start_streamlit() -> subprocess.Popen:
    print("Starting GUI: Streamlit (:8501)...")
    return subprocess.Popen([sys.executable, "-m", "streamlit", "run", "src/gui/streamlit_app.py"])


def _start_gradio() -> subprocess.Popen:
    print("Starting GUI: Gradio (:7860)...")
    return subprocess.Popen([sys.executable, "-m", "src.gui.gradio_app"])


def _start_docker_compose(build: bool, streamlit: bool, gradio: bool) -> subprocess.Popen:
    # `api` has no profile in docker-compose.yml, so it always starts;
    # --profile activates the opt-in streamlit/gradio services on top of it
    # - one `up` command brings up every requested container together.
    cmd = ["docker", "compose"]
    if streamlit:
        cmd += ["--profile", "streamlit"]
    if gradio:
        cmd += ["--profile", "gradio"]
    cmd.append("up")
    if build:
        cmd.append("--build")

    started = ["API"]
    if streamlit:
        started.append("Streamlit")
    if gradio:
        started.append("Gradio")
    rebuild_note = ", rebuilding first" if build else ""
    print(f"Starting via docker compose ({', '.join(started)}{rebuild_note})...")
    return subprocess.Popen(cmd)


def _stop_docker_compose() -> None:
    print("Stopping: docker compose down...")
    subprocess.run(["docker", "compose", "down"])


def main() -> None:
    args = _parse_args()

    if args.docker:
        processes = [_start_docker_compose(args.build, args.streamlit, args.gradio)]
    else:
        processes = [_start_uvicorn()]
        if args.streamlit:
            processes.append(_start_streamlit())
        if args.gradio:
            processes.append(_start_gradio())

    print("Press Ctrl+C to stop everything.")
    try:
        for process in processes:
            process.wait()
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            process.wait()
        if args.docker:
            # docker compose up's own Ctrl+C stops the containers but
            # doesn't remove them - an explicit `down` matches the up/down
            # lifecycle and avoids leftover stopped containers piling up.
            _stop_docker_compose()


if __name__ == "__main__":
    main()
