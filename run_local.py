#!/usr/bin/env python3
"""
Convenience launcher - starts the API and, optionally, the GUI (Streamlit)
together, one Ctrl+C stops everything. Project tooling, not a numbered
concept - same category as dev.py, but for actually running the app
rather than running tests/spikes against it.

Default backend is local uvicorn (fast, --reload works); --docker builds
and runs the real Dockerfile image instead, closer to what Render actually
runs, at the cost of a slower start and no live-reload. The GUI is opt-in
either way via --gui, since day-to-day API work doesn't need it running.

Usage:
    uv run python run_local.py                   # uvicorn only (default)
    uv run python run_local.py --gui             # uvicorn + Streamlit
    uv run python run_local.py --docker          # Docker build + run, API only
    uv run python run_local.py --docker --gui    # Docker + Streamlit

Requires: uv sync --extra dev --extra gui (gui extra only needed for --gui)
"""

from __future__ import annotations

import argparse
import subprocess
import sys

DOCKER_IMAGE_TAG = "lightyear-ai"
DOCKER_PORT = 8000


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
        help="Run the API via `docker build` + `docker run` instead of local uvicorn.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Also start the Streamlit GUI (src/gui/streamlit_app.py).",
    )
    return parser.parse_args()


def _start_uvicorn() -> subprocess.Popen:
    print("Starting API: local uvicorn (:8000, --reload)...")
    return subprocess.Popen([sys.executable, "-m", "uvicorn", "src.api.main:app", "--reload"])


def _start_docker() -> subprocess.Popen:
    print(f"Building Docker image ({DOCKER_IMAGE_TAG})...")
    build = subprocess.run(["docker", "build", "-t", DOCKER_IMAGE_TAG, "."])
    if build.returncode != 0:
        print("Docker build failed - see output above.")
        sys.exit(1)

    print(f"Starting API: Docker container (:{DOCKER_PORT})...")
    return subprocess.Popen(
        [
            "docker", "run", "--rm",
            "-p", f"{DOCKER_PORT}:8000",
            "--env-file", ".env",
            DOCKER_IMAGE_TAG,
        ]
    )


def _start_streamlit() -> subprocess.Popen:
    print("Starting GUI: Streamlit (:8501)...")
    return subprocess.Popen([sys.executable, "-m", "streamlit", "run", "src/gui/streamlit_app.py"])


def main() -> None:
    args = _parse_args()

    processes = [_start_docker() if args.docker else _start_uvicorn()]
    if args.gui:
        processes.append(_start_streamlit())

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


if __name__ == "__main__":
    main()
