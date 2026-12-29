from os import environ

from database import _connection, books
from database.review_record import ReviewRecord


_published = "moderation_status = 'Accepted'"
_fields = "id, book_description_id, text, rating, user_id, moderation_status"


def _review_record(row: tuple) -> ReviewRecord:
    if row[-1] not in ("integer", "null"):
        raise ValueError("Stored review rating must be an integer")
    return ReviewRecord(*row[:-1])


def initialize() -> None:
    books.initialize()
    with _connection() as db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY,
                book_description_id INTEGER NOT NULL,
                text TEXT,
                rating INTEGER,
                user_id INTEGER,
                moderation_status TEXT NOT NULL DEFAULT 'New',
                decline_reason TEXT
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS reviews_by_book ON reviews(book_description_id, moderation_status)")
        db.execute("CREATE INDEX IF NOT EXISTS reviews_by_user ON reviews(user_id)")
        db.execute("""
            CREATE TABLE IF NOT EXISTS review_sequence (
                singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                last_id INTEGER NOT NULL
            )
        """)
        db.execute("""
            INSERT OR IGNORE INTO review_sequence (singleton, last_id)
            SELECT 1, COALESCE(MAX(id), 0) FROM reviews
        """)
        db.execute("""
            CREATE TRIGGER IF NOT EXISTS advance_review_sequence AFTER INSERT ON reviews
            BEGIN
                UPDATE review_sequence SET last_id = MAX(last_id, NEW.id);
            END
        """)
        if "HW12_SEED_DEMO_DATA" not in environ or db.execute(
            "SELECT last_id FROM review_sequence WHERE singleton = 1"
        ).fetchone()[0] != 0:
            return
        db.executemany(
            """
            INSERT INTO reviews (text, rating, moderation_status, decline_reason, book_description_id)
            SELECT ?, ?, ?, ?, id FROM book_descriptions WHERE id = ? AND title = ? AND seller_id = 0
            """,
            [
                (
                    "Сначала я завёл закладку со списком героев, потому что к концу первого вечера уже "
                    "путал князя Василия с князем Николаем. Через неделю закладка потерялась, а я заметил "
                    "это только в конце второго тома. К тому времени Ростовых узнавал по одному разговору "
                    "за столом. Больше всего запомнилась охота и вечер у дядюшки, когда Наташа вдруг пускается "
                    "в пляс. Пока читал, казалось, что сам слышу гитару и вижу, как остальные притихли.\n\n"
                    "Военные главы мне дались труднее. Помогло посмотреть на карте, где находятся места "
                    "действия, и вернуться к первым впечатлениям Пьера на Бородинском поле. Теперь хочу "
                    "перечитать начало и проследить, как меняется его отношение к Наполеону. За долгие "
                    "исторические отступления в последнем томе снимаю один балл.",
                    4, "Accepted", None, 1, "Война и мир",
                ),
                ("Перечитала спустя десять лет. На этот раз больше всего переживала за княжну Марью.",
                 5, "Accepted", None, 1, "Война и мир"),
                ("Только начал читать второй том.", 3, "New", None, 1, "Война и мир"),
                ("Хочу продать свою книгу.", 1, "Declined", "Объявление о продаже", 1, "Война и мир"),
            ],
        )


def get_review(id: int) -> ReviewRecord:
    with _connection() as db:
        row = db.execute(
            f"SELECT {_fields}, typeof(rating) FROM reviews WHERE id = ?",
            (id,),
        ).fetchone()
    if row is None:
        raise KeyError(id)
    return _review_record(row)


def for_books(ids: list[int]) -> list[ReviewRecord]:
    if not ids:
        return []
    records = []
    with _connection() as db:
        for start in range(0, len(ids), 900):
            batch = ids[start:start + 900]
            placeholders = ",".join("?" for _ in batch)
            rows = db.execute(
                f"SELECT {_fields}, typeof(rating) FROM reviews WHERE book_description_id IN ({placeholders}) AND {_published} "
                "ORDER BY book_description_id, id",
                batch,
            )
            records.extend(_review_record(row) for row in rows)
    return records


def for_user(user_id: int) -> list[int]:
    with _connection() as db:
        rows = db.execute("SELECT id FROM reviews WHERE user_id = ? ORDER BY id", (user_id,))
        return [row[0] for row in rows]


def set_moderation_status(review_id: int, status: str) -> None:
    with _connection() as db:
        result = db.execute(
            "UPDATE reviews SET moderation_status = ? WHERE id = ?", (status, review_id),
        )
        if result.rowcount == 0:
            raise KeyError(review_id)


def pending_reviews() -> list[ReviewRecord]:
    with _connection() as db:
        rows = db.execute(
            f"SELECT {_fields}, typeof(rating) FROM reviews WHERE moderation_status = 'New' ORDER BY id",
        )
        return [_review_record(row) for row in rows]


def save(record: ReviewRecord) -> int:
    if record.moderation_status != "New":
        raise ValueError("Expected a new review")
    with _connection() as db:
        row = db.execute(
            """
            INSERT INTO reviews (id, book_description_id, text, rating, user_id, moderation_status)
            SELECT last_id + 1, ?, ?, ?, ?, 'New' FROM review_sequence
            WHERE EXISTS (SELECT 1 FROM book_descriptions WHERE id = ?)
              AND EXISTS (SELECT 1 FROM users WHERE id = ?)
            RETURNING id
            """,
            (record.book_description_id, record.text, record.rating, record.user_id,
             record.book_description_id, record.user_id),
        ).fetchone()
        if row is None:
            raise KeyError("Unknown book or author")
        return row[0]


def delete(review_id: int, user_id: int) -> None:
    with _connection() as db:
        result = db.execute(
            "DELETE FROM reviews WHERE id = ? AND user_id = ? AND moderation_status IN ('New', 'Declined')",
            (review_id, user_id),
        )
        if result.rowcount == 0:
            if db.execute("SELECT 1 FROM reviews WHERE id = ?", (review_id,)).fetchone() is None:
                raise KeyError(review_id)
            raise PermissionError("Only the author's unpublished review can be deleted")
