"""
Simple SQLite persistence layer for quizzes and their questions.

Each quiz has a name and an ordered list of questions. A question has a
`type`:
  - "mc" (multiple choice): one correct option, stored in correct_index.
  - "tf" (true/false): same shape as "mc", options are always
    ["True", "False"], correct_index is 0 or 1.
  - "ms" (multi-select, 2-4 correct answers): several correct options,
    stored as a JSON list of indices in correct_indices.
"""
import json
import os
import sqlite3
from datetime import datetime

from .paths import DB_PATH  # data/quizzes.db (next to the .exe in the packaged app)


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS quizzes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id INTEGER NOT NULL,
            position INTEGER NOT NULL,
            text TEXT NOT NULL,
            question_type TEXT NOT NULL DEFAULT 'mc',
            options TEXT NOT NULL,
            correct_index INTEGER,
            correct_indices TEXT,
            FOREIGN KEY (quiz_id) REFERENCES quizzes (id) ON DELETE CASCADE
        )
        """
    )
    # Added later: optional picture per question (file name in data/images/).
    # Older databases get the column added automatically.
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(questions)").fetchall()}
    if "image" not in cols:
        conn.execute("ALTER TABLE questions ADD COLUMN image TEXT")
    conn.commit()
    conn.close()


def list_quizzes():
    conn = get_connection()
    rows = conn.execute("SELECT id, name, created_at FROM quizzes ORDER BY created_at DESC").fetchall()
    quizzes = []
    for r in rows:
        count = conn.execute(
            "SELECT COUNT(*) AS c FROM questions WHERE quiz_id = ?", (r["id"],)
        ).fetchone()["c"]
        quizzes.append(
            {"id": r["id"], "name": r["name"], "created_at": r["created_at"], "question_count": count}
        )
    conn.close()
    return quizzes


def list_quizzes_for_search():
    """
    Every quiz with its question count, creation date, and the text of its
    questions and answers, for the searchable quiz lists. Two queries total.
    """
    conn = get_connection()
    quizzes = {
        r["id"]: {"id": r["id"], "name": r["name"], "created_at": r["created_at"], "questions": []}
        for r in conn.execute("SELECT id, name, created_at FROM quizzes").fetchall()
    }
    for r in conn.execute("SELECT quiz_id, text, options FROM questions ORDER BY quiz_id, position").fetchall():
        if r["quiz_id"] in quizzes:
            quizzes[r["quiz_id"]]["questions"].append({"text": r["text"], "options": json.loads(r["options"])})
    conn.close()
    out = sorted(quizzes.values(), key=lambda q: q["created_at"], reverse=True)
    for q in out:
        q["question_count"] = len(q["questions"])
    return out


def images_in_use():
    """File names of every picture used by any saved question."""
    conn = get_connection()
    rows = conn.execute("SELECT DISTINCT image FROM questions WHERE image IS NOT NULL").fetchall()
    conn.close()
    return {r["image"] for r in rows}


def get_quiz(quiz_id):
    conn = get_connection()
    q = conn.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not q:
        conn.close()
        return None
    rows = conn.execute(
        "SELECT * FROM questions WHERE quiz_id = ? ORDER BY position ASC", (quiz_id,)
    ).fetchall()
    conn.close()
    questions = []
    for r in rows:
        questions.append(
            {
                "id": r["id"],
                "text": r["text"],
                "type": r["question_type"],
                "options": json.loads(r["options"]),
                "correct_index": r["correct_index"],
                "correct_indices": json.loads(r["correct_indices"]) if r["correct_indices"] else None,
                "image": r["image"],
            }
        )
    return {"id": q["id"], "name": q["name"], "questions": questions}


def create_quiz(name, questions):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO quizzes (name, created_at) VALUES (?, ?)",
        (name, datetime.utcnow().isoformat()),
    )
    quiz_id = cur.lastrowid
    _insert_questions(conn, quiz_id, questions)
    conn.commit()
    conn.close()
    return quiz_id


def unique_quiz_name(name):
    """Return name, or 'name (2)', 'name (3)'... if a quiz already uses it."""
    conn = get_connection()
    taken = {r["name"] for r in conn.execute("SELECT name FROM quizzes").fetchall()}
    conn.close()
    if name not in taken:
        return name
    n = 2
    while f"{name} ({n})" in taken:
        n += 1
    return f"{name} ({n})"


def duplicate_quiz(quiz_id):
    """
    Copy a saved quiz and all its questions as "Copy of <name>" (or
    "Copy of <name> (2)" etc. if that name is taken). Returns the new quiz's
    id, or None if the original doesn't exist.
    """
    quiz = get_quiz(quiz_id)
    if not quiz:
        return None
    return create_quiz(unique_quiz_name(f"Copy of {quiz['name']}"), quiz["questions"])


def update_quiz(quiz_id, name, questions):
    conn = get_connection()
    conn.execute("UPDATE quizzes SET name = ? WHERE id = ?", (name, quiz_id))
    conn.execute("DELETE FROM questions WHERE quiz_id = ?", (quiz_id,))
    _insert_questions(conn, quiz_id, questions)
    conn.commit()
    conn.close()


def delete_quiz(quiz_id):
    conn = get_connection()
    conn.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
    conn.commit()
    conn.close()


def _insert_questions(conn, quiz_id, questions):
    for i, q in enumerate(questions):
        qtype = q.get("type", "mc")
        correct_index = q.get("correct_index") if qtype in ("mc", "tf") else None
        correct_indices = json.dumps(q["correct_indices"]) if qtype == "ms" else None
        conn.execute(
            """INSERT INTO questions
               (quiz_id, position, text, question_type, options, correct_index, correct_indices, image)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                quiz_id,
                i,
                q["text"],
                qtype,
                json.dumps(q["options"]),
                correct_index,
                correct_indices,
                q.get("image") or None,
            ),
        )
