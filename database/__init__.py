import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .user_credentials import UserCredentials
from .user_record import UserRecord


@contextmanager
def _connection():
    path = os.environ.get("DB_PATH") or Path(__file__).with_name("db.sqlite3")
    try:
        db = sqlite3.connect(path)
        try:
            with db:
                yield db
        finally:
            db.close()
    except sqlite3.Error as error:
        raise OSError("Database unavailable") from error


def initialize():
    with _connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)


def insert_user(credentials: UserCredentials) -> UserRecord | None:
    with _connection() as db:
        row = db.execute(
            "INSERT INTO users (name, password_hash) VALUES (?, ?) "
            "ON CONFLICT(name) DO NOTHING RETURNING id, name",
            (credentials.name, credentials.password_hash),
        ).fetchone()
    return UserRecord(*row) if row else None


def find_user(credentials: UserCredentials) -> UserRecord | None:
    with _connection() as db:
        row = db.execute(
            "SELECT id, name FROM users WHERE name = ? AND password_hash = ?",
            (credentials.name, credentials.password_hash),
        ).fetchone()
    return UserRecord(*row) if row else None


def read_password_hash(name: str) -> str | None:
    with _connection() as db:
        row = db.execute("SELECT password_hash FROM users WHERE name = ?", (name,)).fetchone()
    return row[0] if row else None
