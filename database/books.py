from dataclasses import astuple
from os import environ

from database import _connection
from database.book_record import BookRecord


_columns = "id, seller_id, title, author, category, cover_file_name, catalog_id, actual_offer_id"


_sample_books = [
    ("Война и мир", "Лев Толстой", "Роман", "war-and-peace.svg"),
    ("Анна Каренина", "Лев Толстой", "Роман", "anna-karenina.svg"),
    ("Преступление и наказание", "Фёдор Достоевский", "Роман", "crime-and-punishment.svg"),
    ("Капитанская дочка", "Александр Пушкин", "Повесть", "captains-daughter.svg"),
    ("Ревизор", "Николай Гоголь", "Комедия", "inspector-general.svg"),
    ("Вишнёвый сад", "Антон Чехов", "Пьеса", "cherry-orchard.svg"),
]


def initialize() -> None:
    with _connection() as db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'book_descriptions'").fetchone():
            if "HW12_SEED_DEMO_DATA" in environ:
                db.executemany(
                    """UPDATE book_descriptions SET cover_file_name = ?
                       WHERE id = ? AND seller_id = 0 AND title = ? AND cover_file_name IS NULL""",
                    [(cover, i, title) for i, (title, _, _, cover) in enumerate(_sample_books, 1)],
                )
                if db.execute("SELECT 1 FROM book_descriptions LIMIT 1").fetchone() is None:
                    db.executemany(
                        "INSERT INTO book_descriptions (seller_id, title, author, category, cover_file_name) VALUES (0, ?, ?, ?, ?)",
                        _sample_books,
                    )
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
        if "HW12_SEED_DEMO_DATA" in environ:
            db.executemany(
                "INSERT INTO book_descriptions (seller_id, title, author, category, cover_file_name) VALUES (0, ?, ?, ?, ?)",
                _sample_books,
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
