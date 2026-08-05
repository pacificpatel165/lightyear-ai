#!/usr/bin/env python3
"""
Convenience launcher - starts the API (uvicorn) and the GUI (Streamlit)
together, one Ctrl+C stops both. Project tooling, not a numbered concept -
same category as dev.py, but for actually running the app rather than
running tests/spikes against it.

Run with:
    uv run python run_local.py

Requires both extras installed: uv sync --extra dev --extra gui
"""

from __future__ import annotations

import subprocess
import sys


def main() -> None:
    processes = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "src.api.main:app", "--reload"]),
        subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "src/gui/streamlit_app.py"]
        ),
    ]
    print("Started API (uvicorn, :8000) and GUI (Streamlit, :8501). Press Ctrl+C to stop both.")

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
