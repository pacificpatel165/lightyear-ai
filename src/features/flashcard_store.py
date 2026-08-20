"""
SQLite persistence for flashcard scheduling state (Track E, Concept 30).

A real local database (data/flashcards.db, gitignored - local runtime
state, not source content, same reasoning as data/chroma_db/), chosen over a
plain JSON file specifically so "which cards are due today" is an actual
SQL query rather than loading everything into Python and filtering by
hand - see the Concept 29 design checkpoint in docs/learning-log.md.
"""

from __future__ import annotations

import datetime
import logging
import sqlite3
from pathlib import Path

from src.features.sm2 import next_review_date, sm2_update

logger = logging.getLogger(__name__)

_DB_PATH = "data/flashcards.db"

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS flashcards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    front TEXT NOT NULL,
    back TEXT NOT NULL,
    source_chunk_id TEXT NOT NULL,
    ease_factor REAL NOT NULL DEFAULT 2.5,
    interval INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    next_review_date TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""


def get_connection() -> sqlite3.Connection:
    Path(_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(_CREATE_TABLE_SQL)
    conn.commit()
    return conn


def add_flashcard(front: str, back: str, source_chunk_id: str) -> int:
    """Inserts a new flashcard with SM-2's default starting state, due
    immediately. Returns its id."""
    today = datetime.date.today().isoformat()
    now = datetime.datetime.now().isoformat()

    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO flashcards (front, back, source_chunk_id, ease_factor, interval, "
            "repetitions, next_review_date, created_at) VALUES (?, ?, ?, 2.5, 0, 0, ?, ?)",
            (front, back, source_chunk_id, today, now),
        )
        conn.commit()
        card_id = cursor.lastrowid
        logger.info("Added flashcard id=%d front=%r (due %s)", card_id, front, today)
        return card_id
    finally:
        conn.close()


def get_all_flashcards() -> list[dict]:
    """Returns every flashcard regardless of due date - used by recommendations.py (Concept 32)."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM flashcards ORDER BY id").fetchall()
        cards = [dict(row) for row in rows]
        logger.info("Loaded %d flashcard(s) total", len(cards))
        return cards
    finally:
        conn.close()


def get_due_flashcards(as_of: str | None = None) -> list[dict]:
    """Returns every flashcard whose next_review_date is on or before
    `as_of` (defaults to today)."""
    as_of = as_of or datetime.date.today().isoformat()

    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM flashcards WHERE next_review_date <= ? ORDER BY next_review_date",
            (as_of,),
        ).fetchall()
        due = [dict(row) for row in rows]
        logger.info("Found %d flashcard(s) due as of %s", len(due), as_of)
        return due
    finally:
        conn.close()


def review_flashcard(card_id: int, grade: int) -> dict:
    """
    Applies sm2_update() to flashcard `card_id` based on `grade` (0-5),
    persists the new state, and returns it as a dict.
    """
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
        if row is None:
            raise ValueError(f"No flashcard with id={card_id}")

        new_ease, new_interval, new_repetitions = sm2_update(
            row["ease_factor"], row["interval"], row["repetitions"], grade
        )
        new_due = next_review_date(new_interval)

        conn.execute(
            "UPDATE flashcards SET ease_factor = ?, interval = ?, repetitions = ?, "
            "next_review_date = ? WHERE id = ?",
            (new_ease, new_interval, new_repetitions, new_due, card_id),
        )
        conn.commit()
        logger.info("Reviewed flashcard id=%d grade=%d -> next review %s", card_id, grade, new_due)
        return {
            "id": card_id,
            "ease_factor": new_ease,
            "interval": new_interval,
            "repetitions": new_repetitions,
            "next_review_date": new_due,
        }
    finally:
        conn.close()


def reset_db() -> None:
    """Deletes all flashcards - mainly for tests."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM flashcards")
        conn.commit()
        logger.info("Flashcards table cleared")
    finally:
        conn.close()
