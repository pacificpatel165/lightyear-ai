"""
Grounded prompt builder (Track S, Concept 7).

Crude on purpose: one fixed template, no citation-format validation. Track D
(Concept 23) replaces this with real citation formatting checked against
docs/eval-questions.md, not eyeballed.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def build_prompt(question: str, chunks: list[dict]) -> str:
    """
    chunks: the list of hits from src.retrieval.retriever.retrieve(),
    i.e. [{"chunk_id", "doc_id", "text", "distance"}, ...]
    """
    context = "\n\n".join(f"[{c['chunk_id']}] {c['text']}" for c in chunks)

    prompt = (
        "Answer the question using ONLY the context below. "
        "Cite the chunk id(s) you used in square brackets, like [chunk-id]. "
        "If the context doesn't contain the answer, say you don't know — "
        "do not guess or use outside knowledge.\n\n"
        f"Context:\n{context}\n\n"
        f"Question: {question}\n"
        "Answer:"
    )

    logger.info(
        "Built grounded prompt: %d chars, %d chunk(s) as context", len(prompt), len(chunks)
    )
    return prompt
