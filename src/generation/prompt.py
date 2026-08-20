"""
Grounded prompt builder (Track S Concept 7, hardened in Track D Concept 23).

Two things the spike's version left crude, closed here:
  - Citation validity was only ever eyeballed - nothing stopped the model
    from citing a chunk id that was never actually in the context. The
    prompt now explicitly enumerates the only valid ids, and
    validate_citations() checks an answer's citations against the real
    chunk ids afterward, so this is a checked property, not a hope.
  - An empty `chunks` list (retrieval found nothing) used to still build a
    prompt and call the LLM, trusting it to say "I don't know." That
    outcome is fully deterministic - NO_CONTEXT_MESSAGE lets callers skip
    the LLM call entirely for that case, saving a real API call.
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

# Matches a [chunk-id]-style citation - chunk ids are made of word chars and
# hyphens (see chunk_documents() in src/ingestion/chunker.py: "{doc_id}-{i}").
_CITATION_RE = re.compile(r"\[([\w\-]+)\]")

# Returned by callers directly (no LLM call) when retrieval found no chunks -
# there is no context to ground an answer in, so there is nothing for the
# model to legitimately do here.
NO_CONTEXT_MESSAGE = "I don't know — no relevant information was found for this question."


def build_prompt(question: str, chunks: list[dict], history_text: str = "") -> str:
    """
    chunks: the list of hits from a retriever function in
    src.retrieval.retriever, i.e. [{"chunk_id", "doc_id", "text", ...}, ...].
    Callers should check for an empty `chunks` list themselves and use
    NO_CONTEXT_MESSAGE instead of calling build_prompt()/generate() at all.

    history_text: optional, from src.generation.session.format_history_for_prompt()
    (Track D, Concept 25) - recent conversation turns so multi-turn follow-ups
    read coherently. Default "" preserves the original single-shot prompt
    exactly, so existing callers/tests are unaffected.
    """
    known_ids = ", ".join(c["chunk_id"] for c in chunks) or "(none)"
    context = "\n\n".join(f"[{c['chunk_id']}] {c['text']}" for c in chunks)
    history_block = (
        f"Conversation so far:\n{history_text}\n\n"
        "If the Question below uses a vague or ambiguous reference (like "
        "'it' or 'the Moon'), prefer the interpretation that continues the "
        "topic of the most recent turn above, rather than the most common "
        "general meaning.\n\n"
        if history_text
        else ""
    )

    prompt = (
        "Answer the question using ONLY the context below. "
        f"The only valid chunk ids you may cite are: {known_ids}. "
        "Cite the exact chunk id(s) you used, in square brackets, immediately "
        "after each fact — never invent an id that is not in that list, and "
        "never cite an id unless you actually used it. "
        "If the context doesn't contain the answer, say you don't know — "
        "do not guess or use outside knowledge. "
        "The conversation so far (if any) is for background only — base your "
        "answer on the Context below, even if the conversation alone doesn't "
        "mention it.\n\n"
        f"{history_block}"
        f"Context:\n{context}\n\n"
        f"Question: {question}\n"
        "Answer:"
    )

    logger.info(
        "Built grounded prompt: %d chars, %d chunk(s) as context, history=%s",
        len(prompt),
        len(chunks),
        bool(history_text),
    )
    return prompt


def extract_citations(answer: str) -> list[str]:
    """Returns every [chunk-id]-style citation found in `answer`, in order, duplicates kept."""
    return _CITATION_RE.findall(answer)


def validate_citations(answer: str, chunks: list[dict]) -> list[str]:
    """
    Returns the cited ids in `answer` that do NOT correspond to any chunk
    actually passed in `chunks` - i.e. citations the model invented. An
    empty list means every citation is real; this is the checked property
    the module docstring promises instead of eyeballing it.
    """
    known_ids = {c["chunk_id"] for c in chunks}
    cited_ids = extract_citations(answer)
    hallucinated = [cid for cid in cited_ids if cid not in known_ids]
    if hallucinated:
        logger.warning("Answer cites unknown chunk id(s): %s", hallucinated)
    return hallucinated
