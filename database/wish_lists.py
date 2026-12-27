import database
from database import _connection, books
from database.wish_list_record import WishListRecord


def initialize() -> None:
    database.initialize()
    books.initialize()
    with _connection() as db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS wish_lists (
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                PRIMARY KEY (user_id, name),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS wish_list_books (
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                book_description_id INTEGER NOT NULL,
                position INTEGER NOT NULL,
                PRIMARY KEY (user_id, name, book_description_id),
                UNIQUE (user_id, name, position),
                FOREIGN KEY (user_id, name) REFERENCES wish_lists(user_id, name) ON DELETE CASCADE,
                FOREIGN KEY (book_description_id) REFERENCES book_descriptions(id) ON DELETE CASCADE
            )
        """)


def get_wish_list(user_id: int, name: str) -> WishListRecord:
    with _connection() as db:
        if db.execute(
            "SELECT 1 FROM wish_lists WHERE user_id = ? AND name = ?", (user_id, name),
        ).fetchone() is None:
            raise KeyError((user_id, name))
        rows = db.execute(
            "SELECT book_description_id FROM wish_list_books WHERE user_id = ? AND name = ? ORDER BY position",
            (user_id, name),
        )
        return WishListRecord(user_id, name, tuple(row[0] for row in rows))


def find(user_id: int, name: str) -> list[WishListRecord]:
    with _connection() as db:
        rows = db.execute("SELECT name FROM wish_lists WHERE user_id = ? ORDER BY rowid", (user_id,))
        query = name.casefold()
        return [WishListRecord(user_id, row[0]) for row in rows if query in row[0].casefold()]


def save(record: WishListRecord) -> None:
    if not record.name.strip():
        raise ValueError("Wish list name cannot be empty")
    book_ids = record.book_description_ids
    if book_ids is None:
        raise ValueError("Wish list books must be loaded before saving")
    if len(set(book_ids)) != len(book_ids):
        raise ValueError("Duplicate books in wish list")

    with _connection() as db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM users WHERE id = ?", (record.user_id,)).fetchone() is None:
            raise KeyError(record.user_id)
        existing_ids = set()
        for start in range(0, len(book_ids), 900):
            batch = book_ids[start:start + 900]
            placeholders = ",".join("?" for _ in batch)
            rows = db.execute(f"SELECT id FROM book_descriptions WHERE id IN ({placeholders})", batch)
            existing_ids.update(row[0] for row in rows)
        for book_id in book_ids:
            if book_id not in existing_ids:
                raise KeyError(book_id)
        db.execute(
            "INSERT INTO wish_lists (user_id, name) VALUES (?, ?) ON CONFLICT(user_id, name) DO NOTHING",
            (record.user_id, record.name),
        )
        db.execute(
            "DELETE FROM wish_list_books WHERE user_id = ? AND name = ?", (record.user_id, record.name),
        )
        db.executemany(
            "INSERT INTO wish_list_books (user_id, name, book_description_id, position) VALUES (?, ?, ?, ?)",
            ((record.user_id, record.name, book_id, position) for position, book_id in enumerate(book_ids)),
        )


def delete(user_id: int, name: str) -> None:
    with _connection() as db:
        db.execute("DELETE FROM wish_list_books WHERE user_id = ? AND name = ?", (user_id, name))
        result = db.execute("DELETE FROM wish_lists WHERE user_id = ? AND name = ?", (user_id, name))
        if result.rowcount == 0:
            raise KeyError((user_id, name))
