#!/usr/bin/env python3
"""
Convenience launcher - starts the API and, optionally, the GUI (Streamlit)
together, one Ctrl+C stops everything. Project tooling, not a numbered
concept - same category as dev.py, but for actually running the app
rather than running tests/spikes against it.

Default backend is local uvicorn (fast, --reload works); --docker runs the
real Dockerfile image via `docker compose` instead, closer to what Render
actually runs. Compose only builds on the very first `up` (or whenever you
pass --build) - it does NOT rebuild on every run, unlike a bare
`docker build && docker run`, which re-validates every layer (mostly cache
hits, but not free) every single time. Pass --build after you've actually
changed code/dependencies; leave it off otherwise. The GUI is opt-in
either way via --gui, since day-to-day API work doesn't need it running.

Usage:
    uv run python run_local.py                     # uvicorn only (default)
    uv run python run_local.py --gui                # uvicorn + Streamlit
    uv run python run_local.py --gradio             # uvicorn + Gradio (Track I)
    uv run python run_local.py --gui --gradio       # uvicorn + both GUIs
    uv run python run_local.py --docker             # docker compose up, API only
    uv run python run_local.py --docker --build     # force a rebuild first
    uv run python run_local.py --docker --gui       # docker compose + Streamlit

Requires: uv sync --extra dev --extra gui (gui extra covers both Streamlit
and Gradio - see pyproject.toml)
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
        help="Run the API via `docker compose up` instead of local uvicorn.",
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="With --docker, force a rebuild (docker compose up --build). "
        "Ignored without --docker. Only needed after real code/dependency changes.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Also start the Streamlit GUI (src/gui/streamlit_app.py).",
    )
    parser.add_argument(
        "--gradio",
        action="store_true",
        help="Also start the Gradio GUI (src/gui/gradio_app.py, Track I).",
    )
    return parser.parse_args()


def _start_uvicorn() -> subprocess.Popen:
    print("Starting API: local uvicorn (:8000, --reload)...")
    return subprocess.Popen([sys.executable, "-m", "uvicorn", "src.api.main:app", "--reload"])


def _start_docker_compose(build: bool) -> subprocess.Popen:
    cmd = ["docker", "compose", "up"]
    if build:
        cmd.append("--build")
    print(f"Starting API: docker compose (:8000{', rebuilding first' if build else ''})...")
    return subprocess.Popen(cmd)


def _stop_docker_compose() -> None:
    print("Stopping API: docker compose down...")
    subprocess.run(["docker", "compose", "down"])


def _start_streamlit() -> subprocess.Popen:
    print("Starting GUI: Streamlit (:8501)...")
    return subprocess.Popen([sys.executable, "-m", "streamlit", "run", "src/gui/streamlit_app.py"])


def _start_gradio() -> subprocess.Popen:
    print("Starting GUI: Gradio (:7860)...")
    return subprocess.Popen([sys.executable, "-m", "src.gui.gradio_app"])


def main() -> None:
    args = _parse_args()

    processes = [_start_docker_compose(args.build) if args.docker else _start_uvicorn()]
    if args.gui:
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
