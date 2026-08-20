"""
Flashcard extraction (Track E, Concept 30).

Same pattern as quiz.py (Concept 28): retrieve grounded context for a
topic, ask the LLM for one structured Flashcard via generate_structured()
(Concept 27), citing exactly one of the retrieved chunk ids. The returned
Flashcard is content only (front/back/source_chunk_id) - SM-2 scheduling
state is added when it's persisted via flashcard_store.add_flashcard(),
not here.
"""

from __future__ import annotations

import logging

from pydantic import BaseModel

from src.generation.structured_output import build_structured_prompt, generate_structured
from src.retrieval.retriever import retrieve_configured

logger = logging.getLogger(__name__)


class Flashcard(BaseModel):
    front: str
    back: str
    source_chunk_id: str


def generate_flashcard(topic: str, top_k: int = 3) -> Flashcard:
    """
    Retrieves chunks about `topic`, then asks the LLM to produce one
    grounded flashcard (a question/prompt on the front, the answer on the
    back) as a validated Flashcard.

    Raises ValueError if retrieval finds nothing - same "fail loudly rather
    than fabricate" stance as quiz.py's generate_quiz_question().
    """
    chunks = retrieve_configured(topic, top_k=top_k)
    if not chunks:
        raise ValueError(f"No chunks retrieved for topic {topic!r} - cannot generate a flashcard.")

    known_ids = [c["chunk_id"] for c in chunks]
    context = "\n\n".join(f"[{c['chunk_id']}] {c['text']}" for c in chunks)

    instructions = (
        f"Using ONLY the context below, write one flashcard (a short question "
        f"or prompt for the front, the answer on the back) testing a single "
        f"key fact about {topic!r}. source_chunk_id must be exactly one of "
        f"these ids: {', '.join(known_ids)} — never invent one.\n\n"
        f"Context:\n{context}"
    )
    prompt = build_structured_prompt(instructions, Flashcard)

    card = generate_structured(prompt, Flashcard)

    # Same "check, don't trust" pattern as quiz.py / Concept 23's validate_citations().
    if card.source_chunk_id not in known_ids:
        logger.warning(
            "Flashcard cites unknown chunk id %r (expected one of %s)",
            card.source_chunk_id,
            known_ids,
        )

    logger.info("Generated flashcard for topic %r: front=%r", topic, card.front)
    return card
