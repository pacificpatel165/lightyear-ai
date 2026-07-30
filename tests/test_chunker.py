"""
Concept 12 — unit tests for the sentence-aware chunker (src/ingestion/chunker.py).

Pure-function tests, no I/O and no LLM calls: split_sentences() and
chunk_text() first in isolation, then chunk_documents() for the
doc_id/chunk_id wiring on top.
"""

from __future__ import annotations

from src.ingestion.chunker import chunk_documents, chunk_text, split_sentences


# --- split_sentences ---


def test_split_sentences_basic():
    text = "The Sun is a star. It is very hot. Mars is red."
    assert split_sentences(text) == [
        "The Sun is a star.",
        "It is very hot.",
        "Mars is red.",
    ]


def test_split_sentences_empty_string():
    assert split_sentences("") == []
    assert split_sentences("   ") == []


def test_split_sentences_no_terminal_punctuation():
    # No sentence-ending punctuation at all -> treated as one sentence.
    assert split_sentences("no punctuation here") == ["no punctuation here"]


def test_split_sentences_handles_question_and_exclamation():
    text = "Is Mars red? Yes it is! It has iron oxide dust."
    assert split_sentences(text) == [
        "Is Mars red?",
        "Yes it is!",
        "It has iron oxide dust.",
    ]


# --- chunk_text ---


def test_chunk_text_empty_input_returns_empty_list():
    assert chunk_text("") == []


def test_chunk_text_single_short_sentence_is_one_chunk():
    text = "Mars is the fourth planet from the Sun."
    assert chunk_text(text, target_chars=400) == [text]


def test_chunk_text_never_cuts_mid_sentence():
    # Force small chunks and confirm every resulting chunk is made only of
    # whole sentences that existed in the original text - never a partial cut.
    text = (
        "Proxima Centauri is the closest star to the Sun. "
        "It is 4.24 light-years away. "
        "It is a red dwarf star. "
        "It hosts at least one known exoplanet."
    )
    original_sentences = set(split_sentences(text))

    chunks = chunk_text(text, target_chars=40, overlap_sentences=1)

    for chunk in chunks:
        for sentence in split_sentences(chunk):
            assert sentence in original_sentences


def test_chunk_text_respects_target_chars_when_sentences_allow():
    # Generous budget -> everything fits in one chunk.
    text = "One. Two. Three."
    assert len(chunk_text(text, target_chars=400)) == 1


def test_chunk_text_overlap_repeats_last_sentence_in_next_chunk():
    text = (
        "Sentence number one is here. "
        "Sentence number two is here. "
        "Sentence number three is here. "
        "Sentence number four is here."
    )
    # Small budget forces multiple chunks; overlap_sentences=1 means the last
    # sentence of each chunk should reappear as the first sentence of the next.
    chunks = chunk_text(text, target_chars=35, overlap_sentences=1)
    assert len(chunks) > 1

    for prev_chunk, next_chunk in zip(chunks, chunks[1:]):
        prev_sentences = split_sentences(prev_chunk)
        next_sentences = split_sentences(next_chunk)
        assert prev_sentences[-1] == next_sentences[0]


def test_chunk_text_no_overlap_when_overlap_sentences_is_zero():
    text = (
        "Sentence number one is here. "
        "Sentence number two is here. "
        "Sentence number three is here. "
        "Sentence number four is here."
    )
    chunks = chunk_text(text, target_chars=35, overlap_sentences=0)
    assert len(chunks) > 1

    # No sentence should repeat across chunk boundaries when overlap is off.
    all_sentences = [s for chunk in chunks for s in split_sentences(chunk)]
    assert len(all_sentences) == len(set(all_sentences))


def test_chunk_text_single_sentence_longer_than_target_is_not_split():
    # A single sentence longer than target_chars must still come back whole -
    # the chunker never splits mid-sentence, even to respect the budget.
    long_sentence = (
        "This is one very long sentence that on its own already exceeds "
        "the tiny target character budget we are about to give it."
    )
    chunks = chunk_text(long_sentence, target_chars=20)
    assert chunks == [long_sentence]


# --- chunk_documents ---


def test_chunk_documents_assigns_doc_id_and_chunk_id():
    docs = [
        {"id": "doc-a", "text": "Alpha sentence one. Alpha sentence two."},
        {"id": "doc-b", "text": "Beta sentence one."},
    ]
    records = chunk_documents(docs, target_chars=400)

    doc_a_records = [r for r in records if r["doc_id"] == "doc-a"]
    doc_b_records = [r for r in records if r["doc_id"] == "doc-b"]

    assert len(doc_a_records) == 1
    assert doc_a_records[0]["chunk_id"] == "doc-a-0"
    assert len(doc_b_records) == 1
    assert doc_b_records[0]["chunk_id"] == "doc-b-0"


def test_chunk_documents_produces_sequential_chunk_ids_for_long_doc():
    long_text = " ".join(f"This is sentence number {i}." for i in range(20))
    docs = [{"id": "doc-long", "text": long_text}]

    records = chunk_documents(docs, target_chars=60, overlap_sentences=1)

    assert len(records) > 1
    chunk_ids = [r["chunk_id"] for r in records]
    assert chunk_ids == [f"doc-long-{i}" for i in range(len(records))]
