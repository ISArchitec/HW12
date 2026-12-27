import os
import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from .user_credentials import UserCredentials
from .user_record import UserRecord


_current_connection: ContextVar[sqlite3.Connection | None] = ContextVar("current_connection", default=None)


@contextmanager
def _connection():
    current = _current_connection.get()
    if current is not None:
        yield current
        return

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


@contextmanager
def transaction(*, write: bool):
    if _current_connection.get() is not None:
        raise RuntimeError("Nested transactions are not supported")
    with _connection() as db:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        token = _current_connection.set(db)
        try:
            yield db.commit
        finally:
            _current_connection.reset(token)


@contextmanager
def atomic(*, write: bool):
    if _current_connection.get() is not None:
        yield
        return
    with transaction(write=write) as commit:
        yield
        commit()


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


def save_user(user_id: int, credentials: UserCredentials) -> None:
    with _connection() as db:
        try:
            result = db.execute(
                "UPDATE users SET name = ?, password_hash = ? WHERE id = ?",
                (credentials.name, credentials.password_hash, user_id),
            )
        except sqlite3.IntegrityError as error:
            raise FileExistsError("Name already taken") from error
        if result.rowcount != 1:
            raise PermissionError("User not found")


def read_user_id(name: str) -> int | None:
    with _connection() as db:
        row = db.execute("SELECT id FROM users WHERE name = ?", (name,)).fetchone()
    return row[0] if row else None


def read_account_by_id(user_id: int) -> tuple[str, str] | None:
    with _connection() as db:
        row = db.execute("SELECT name, password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    return (row[0], row[1]) if row is not None else None


def read_user_name(user_id: int) -> str | None:
    with _connection() as db:
        row = db.execute("SELECT name FROM users WHERE id = ?", (user_id,)).fetchone()
    return row[0] if row else None


def remove_user(user_id: int, password_hash: str | None) -> None:
    with _connection() as db:
        result = db.execute("DELETE FROM users WHERE id = ? AND password_hash = ?", (user_id, password_hash))
        if result.rowcount != 1:
            raise PermissionError("User not found")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'wish_lists'").fetchone():
            db.execute("DELETE FROM wish_list_books WHERE user_id = ?", (user_id,))
            db.execute("DELETE FROM wish_lists WHERE user_id = ?", (user_id,))
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'carts'").fetchone():
            db.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
            db.execute("DELETE FROM carts WHERE user_id = ?", (user_id,))
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'reviews'").fetchone():
            db.execute("UPDATE reviews SET user_id = NULL WHERE user_id = ?", (user_id,))
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'support_requests'").fetchone():
            db.execute("UPDATE support_requests SET user_id = NULL WHERE user_id = ?", (user_id,))
