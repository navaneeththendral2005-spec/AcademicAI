"""Small SQLite persistence layer for the local-first AcademicAI MVP."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import DATABASE_PATH


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect():
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    with connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                processed_at TEXT,
                statistics_json TEXT NOT NULL DEFAULT '{}'
            );
            CREATE INDEX IF NOT EXISTS idx_documents_user_created
                ON documents(user_id, created_at DESC);
            CREATE TABLE IF NOT EXISTS document_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                ordinal INTEGER NOT NULL,
                section TEXT NOT NULL,
                content TEXT NOT NULL,
                page_number INTEGER,
                UNIQUE(document_id, ordinal)
            );
            CREATE INDEX IF NOT EXISTS idx_chunks_doc ON document_chunks(document_id, ordinal);
            CREATE VIRTUAL TABLE IF NOT EXISTS document_chunks_fts USING fts5(content, tokenize='unicode61');
            CREATE TABLE IF NOT EXISTS study_guides (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                kind TEXT NOT NULL,
                title TEXT NOT NULL,
                content_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_study_user ON study_guides(user_id, created_at DESC);
            CREATE TABLE IF NOT EXISTS quiz_attempts (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                guide_id TEXT NOT NULL REFERENCES study_guides(id) ON DELETE CASCADE,
                score REAL NOT NULL,
                total INTEGER NOT NULL,
                answers_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tutor_queries (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                question TEXT NOT NULL,
                citations_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def create_user(user_id: str, email: str, password_hash: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO users(id,email,password_hash,created_at) VALUES(?,?,?,?)",
            (user_id, email.lower().strip(), password_hash, utc_now()),
        )


def get_user_by_email(email: str):
    with connect() as db:
        return db.execute(
            "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
            (email.lower().strip(),),
        ).fetchone()


def get_user(user_id: str):
    with connect() as db:
        return db.execute("SELECT id,email,created_at FROM users WHERE id=?", (user_id,)).fetchone()


def create_session(token_hash: str, user_id: str, expires_at: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO sessions(token_hash,user_id,expires_at,created_at) VALUES(?,?,?,?)",
            (token_hash, user_id, expires_at, utc_now()),
        )


def get_session_user(token_hash: str):
    with connect() as db:
        return db.execute(
            "SELECT u.id,u.email,u.created_at FROM sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token_hash=? AND s.expires_at>?",
            (token_hash, utc_now()),
        ).fetchone()


def delete_session(token_hash: str) -> None:
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))


def create_document(user_id: str, data: dict) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO documents(id,user_id,filename,file_type,file_size,sha256,status,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (data["document_id"], user_id, data["filename"], data["file_type"],
             data["file_size"], data["sha256"], "uploaded", data["uploaded_at"].isoformat()),
        )


def get_document(user_id: str, document_id: str):
    with connect() as db:
        return db.execute(
            "SELECT * FROM documents WHERE id=? AND user_id=?",
            (document_id, user_id),
        ).fetchone()


def list_documents(user_id: str):
    with connect() as db:
        return db.execute(
            "SELECT id,filename,file_type,file_size,sha256,status,created_at,processed_at,statistics_json "
            "FROM documents WHERE user_id=? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()


def update_document_status(user_id: str, document_id: str, status: str, statistics: dict | None = None):
    import json

    with connect() as db:
        db.execute(
            "UPDATE documents SET status=?,processed_at=?,statistics_json=? WHERE id=? AND user_id=?",
            (status, utc_now(), json.dumps(statistics or {}), document_id, user_id),
        )


def replace_document_chunks(user_id: str, document_id: str, chunks: list[dict]) -> None:
    with connect() as db:
        owns_document = db.execute(
            "SELECT 1 FROM documents WHERE id=? AND user_id=?",
            (document_id, user_id),
        ).fetchone()
        if not owns_document:
            raise LookupError("Document not found")
        old_rows = db.execute("SELECT id FROM document_chunks WHERE document_id=?", (document_id,)).fetchall()
        if old_rows:
            db.executemany("DELETE FROM document_chunks_fts WHERE rowid=?", [(row["id"],) for row in old_rows])
        db.execute("DELETE FROM document_chunks WHERE document_id=?", (document_id,))
        for chunk in chunks:
            cursor = db.execute(
                "INSERT INTO document_chunks(user_id,document_id,ordinal,section,content,page_number) "
                "VALUES(?,?,?,?,?,?)",
                (user_id, document_id, chunk["ordinal"], chunk["section"], chunk["content"], chunk.get("page_number")),
            )
            db.execute(
                "INSERT INTO document_chunks_fts(rowid,content) VALUES(?,?)",
                (cursor.lastrowid, chunk["content"]),
            )


def search_chunks(user_id: str, query: str, document_ids: list[str] | None = None, limit: int = 5):
    import re

    terms = re.findall(r"[\w]{2,}", query.lower())
    terms = list(dict.fromkeys(terms))[:16]
    if not terms:
        return []
    expression = " OR ".join(f'"{term.replace(chr(34), chr(34) * 2)}"' for term in terms)
    sql = (
        "SELECT c.*, d.filename, bm25(document_chunks_fts) AS rank "
        "FROM document_chunks_fts JOIN document_chunks c ON c.id=document_chunks_fts.rowid "
        "JOIN documents d ON d.id=c.document_id "
        "WHERE document_chunks_fts MATCH ? AND c.user_id=?"
    )
    args: list[object] = [expression, user_id]
    if document_ids:
        placeholders = ",".join("?" for _ in document_ids)
        sql += f" AND c.document_id IN ({placeholders})"
        args.extend(document_ids)
    sql += " ORDER BY rank LIMIT ?"
    args.append(max(1, min(limit, 10)))
    with connect() as db:
        return db.execute(sql, args).fetchall()


def list_document_chunks(user_id: str, document_id: str):
    with connect() as db:
        return db.execute(
            "SELECT * FROM document_chunks WHERE user_id=? AND document_id=? ORDER BY ordinal",
            (user_id, document_id),
        ).fetchall()


def create_study_guide(guide_id: str, user_id: str, document_id: str, kind: str, title: str, content_json: str):
    with connect() as db:
        db.execute(
            "INSERT INTO study_guides(id,user_id,document_id,kind,title,content_json,created_at) VALUES(?,?,?,?,?,?,?)",
            (guide_id, user_id, document_id, kind, title, content_json, utc_now()),
        )


def get_study_guide(user_id: str, guide_id: str):
    with connect() as db:
        return db.execute("SELECT * FROM study_guides WHERE id=? AND user_id=?", (guide_id, user_id)).fetchone()


def list_study_guides(user_id: str):
    with connect() as db:
        return db.execute(
            "SELECT id,document_id,kind,title,created_at FROM study_guides WHERE user_id=? ORDER BY created_at DESC LIMIT 20",
            (user_id,),
        ).fetchall()


def save_quiz_attempt(attempt_id: str, user_id: str, guide_id: str, score: float, total: int, answers_json: str):
    with connect() as db:
        db.execute(
            "INSERT INTO quiz_attempts(id,user_id,guide_id,score,total,answers_json,created_at) VALUES(?,?,?,?,?,?,?)",
            (attempt_id, user_id, guide_id, score, total, answers_json, utc_now()),
        )


def save_tutor_query(query_id: str, user_id: str, question: str, citations_json: str):
    with connect() as db:
        db.execute(
            "INSERT INTO tutor_queries(id,user_id,question,citations_json,created_at) VALUES(?,?,?,?,?)",
            (query_id, user_id, question, citations_json, utc_now()),
        )


def learning_stats(user_id: str):
    with connect() as db:
        return {
            "documents": db.execute("SELECT COUNT(*) FROM documents WHERE user_id=?", (user_id,)).fetchone()[0],
            "processed_documents": db.execute("SELECT COUNT(*) FROM documents WHERE user_id=? AND status='processed'", (user_id,)).fetchone()[0],
            "study_guides": db.execute("SELECT COUNT(*) FROM study_guides WHERE user_id=?", (user_id,)).fetchone()[0],
            "quiz_attempts": db.execute("SELECT COUNT(*) FROM quiz_attempts WHERE user_id=?", (user_id,)).fetchone()[0],
            "average_quiz_score": db.execute("SELECT AVG(score) FROM quiz_attempts WHERE user_id=?", (user_id,)).fetchone()[0],
        }
