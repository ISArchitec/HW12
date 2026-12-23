from dataclasses import astuple

from database import _connection
from database.book_record import BookRecord


_columns = "id, seller_id, title, author, category, cover_file_name, catalog_id, actual_offer_id"


def initialize() -> None:
    with _connection() as db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'book_descriptions'").fetchone():
            return
        db.execute("""
            CREATE TABLE book_descriptions (
                id INTEGER PRIMARY KEY,
                seller_id INTEGER NOT NULL,
                title TEXT,
                author TEXT,
                category TEXT,
                cover_file_name TEXT,
                catalog_id INTEGER,
                actual_offer_id INTEGER
            )
        """)
        db.executemany(
            "INSERT INTO book_descriptions (seller_id, title, author, category) VALUES (0, ?, ?, ?)",
            [
                ("Война и мир", "Лев Толстой", "Роман"),
                ("Анна Каренина", "Лев Толстой", "Роман"),
                ("Преступление и наказание", "Фёдор Достоевский", "Роман"),
                ("Капитанская дочка", "Александр Пушкин", "Повесть"),
                ("Ревизор", "Николай Гоголь", "Комедия"),
                ("Вишнёвый сад", "Антон Чехов", "Пьеса"),
            ],
        )


def get_book_description(id: int) -> BookRecord:
    with _connection() as db:
        row = db.execute(f"SELECT {_columns} FROM book_descriptions WHERE id = ?", (id,)).fetchone()
    if row is None:
        raise KeyError(id)
    return BookRecord(*row)


def find(name: str) -> list[BookRecord]:
    with _connection() as db:
        db.create_function("casefold", 1, lambda value: (value or "").casefold(), deterministic=True)
        rows = db.execute(
            f"""
            SELECT {_columns} FROM book_descriptions
            WHERE instr(casefold(title), :query) OR instr(casefold(author), :query)
               OR instr(casefold(category), :query)
            ORDER BY instr(casefold(title), :query) > 0 DESC, id
            """,
            {"query": name.casefold()},
        )
        return [BookRecord(*row) for row in rows]


def save(record: BookRecord) -> None:
    with _connection() as db:
        db.execute(
            f"""
            INSERT INTO book_descriptions ({_columns}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                seller_id = excluded.seller_id, title = excluded.title, author = excluded.author,
                category = excluded.category, cover_file_name = excluded.cover_file_name,
                catalog_id = excluded.catalog_id, actual_offer_id = excluded.actual_offer_id
            """,
            astuple(record),
        )
