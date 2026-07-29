"""
Track S, Concept 6 — run this to try naive retrieval against the spike index.

Usage (from repo root; run spike_index.py first if you haven't):
    uv run python -m src.retrieval.spike_query "How far is Proxima Centauri from Earth?"

If no question is given, a default example question is used.
"""

import sys

from src.retrieval.retriever import retrieve
from src.utils.logging_config import configure_logging

DEFAULT_QUESTION = "How far is Proxima Centauri from Earth?"


def main() -> None:
    configure_logging()
    question = " ".join(sys.argv[1:]) or DEFAULT_QUESTION

    hits = retrieve(question, top_k=3)

    print(f"\nQuery: {question}")
    print(f"Top {len(hits)} chunk(s):\n")
    for h in hits:
        print(f"[{h['chunk_id']}] distance={h['distance']:.4f}")
        print(f"  {h['text']}\n")


if __name__ == "__main__":
    main()
