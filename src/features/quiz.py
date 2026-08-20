"""
Quiz generation (Track E, Concept 28).

First real use of structured_output.generate_structured() (Concept 27):
retrieves grounded context for a topic via retrieve_configured() (the same
entry point Q&A uses), then asks the LLM to produce one multiple-choice
question as a validated QuizQuestion object instead of free text. Reuses
the citation-enumeration idea from Concept 23's grounded prompting - the
prompt lists the only valid chunk ids, so the question is grounded the same
way a Q&A answer is, not invented from the model's own knowledge.
"""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field, model_validator

from src.generation.structured_output import build_structured_prompt, generate_structured
from src.retrieval.retriever import retrieve_configured

logger = logging.getLogger(__name__)

NUM_OPTIONS = 4


class QuizQuestion(BaseModel):
    question: str
    options: list[str] = Field(min_length=NUM_OPTIONS, max_length=NUM_OPTIONS)
    correct_index: int
    explanation: str
    source_chunk_id: str

    @model_validator(mode="after")
    def _correct_index_in_range(self) -> "QuizQuestion":
        if not (0 <= self.correct_index < len(self.options)):
            raise ValueError(
                f"correct_index {self.correct_index} is out of range "
                f"for {len(self.options)} options"
            )
        return self


def generate_quiz_question(topic: str, top_k: int = 3) -> QuizQuestion:
    """
    Retrieves chunks about `topic`, then asks the LLM to produce one
    grounded multiple-choice question as a validated QuizQuestion.

    Raises ValueError if retrieval finds nothing - there is no meaningful
    quiz question to generate about a topic with no supporting content,
    same "fail loudly rather than fabricate" stance as the Q&A path's
    NO_CONTEXT_MESSAGE short-circuit (Concept 23), just surfaced as an
    exception here instead of a canned message, since a caller (e.g. a
    future API endpoint) needs to know quiz generation didn't happen.
    """
    chunks = retrieve_configured(topic, top_k=top_k)
    if not chunks:
        raise ValueError(
            f"No chunks retrieved for topic {topic!r} - cannot generate a quiz question."
        )

    known_ids = [c["chunk_id"] for c in chunks]
    context = "\n\n".join(f"[{c['chunk_id']}] {c['text']}" for c in chunks)

    instructions = (
        f"Using ONLY the context below, write one multiple-choice quiz question "
        f"to test understanding of {topic!r}. Provide exactly {NUM_OPTIONS} "
        f"options, only one of which is correct. correct_index is the 0-based "
        f"index of the correct option in the options list. source_chunk_id must "
        f"be exactly one of these ids: {', '.join(known_ids)} — never invent one.\n\n"
        f"Context:\n{context}"
    )
    prompt = build_structured_prompt(instructions, QuizQuestion)

    quiz = generate_structured(prompt, QuizQuestion)

    # Pydantic already validated the JSON *shape* - this checks the *content*
    # is grounded, the same "check, don't trust" pattern as Concept 23's
    # validate_citations(). Logged rather than raised: a quiz feature citing
    # an ungrounded source is a quality issue worth surfacing, not severe
    # enough to fail the whole request the way a Q&A hallucination would be.
    if quiz.source_chunk_id not in known_ids:
        logger.warning(
            "Quiz question cites unknown chunk id %r (expected one of %s)",
            quiz.source_chunk_id,
            known_ids,
        )

    logger.info(
        "Generated quiz question for topic %r: %r (source=%s)",
        topic,
        quiz.question,
        quiz.source_chunk_id,
    )
    return quiz
