from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS students (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    target_roles_json TEXT NOT NULL DEFAULT '[]',
    skills_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS academic_documents (
    id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS academic_chunks (
    id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    faiss_idx INTEGER NOT NULL,
    page_or_section TEXT NOT NULL,
    content TEXT NOT NULL,
    FOREIGN KEY (doc_id) REFERENCES academic_documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS resume_analyses (
    id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL,
    resume_filename TEXT NOT NULL,
    job_title TEXT NOT NULL,
    jd_text TEXT NOT NULL,
    fit_score REAL NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS skill_gaps (
    id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL,
    skill_name TEXT NOT NULL,
    priority TEXT NOT NULL,
    source_analysis_id TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (source_analysis_id) REFERENCES resume_analyses(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    student_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS app_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Lightweight SQLite wrapper for SkillBridge AI."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(
        self,
        default_student_id: str = "default-student",
        default_student_name: str = "Alex Student",
    ) -> None:
        with self.session() as conn:
            conn.executescript(SCHEMA_SQL)
            existing = conn.execute(
                "SELECT id FROM students WHERE id = ?",
                (default_student_id,),
            ).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO students (id, name, target_roles_json, skills_json, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        default_student_id,
                        default_student_name,
                        json.dumps([]),
                        json.dumps([]),
                        utc_now_iso(),
                    ),
                )
