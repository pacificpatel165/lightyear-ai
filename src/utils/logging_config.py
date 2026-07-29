"""
Shared logging setup for every runnable script in this project.

Called once at the top of each entry point's `main()` (spike_ingest,
spike_index, spike_query, ...) so log format/level stays consistent
instead of every script rolling its own basicConfig.
"""

import logging


def configure_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
