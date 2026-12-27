from database import _connection, books
from database.review_record import ReviewRecord


_published = """
    moderation_status = 'Accepted' AND typeof(rating) = 'integer' AND rating BETWEEN 1 AND 5
    AND typeof(text) = 'text' AND trim(text, char(
        9, 10, 11, 12, 13, 28, 29, 30, 31, 32, 133, 160, 5760, 8192, 8193, 8194, 8195,
        8196, 8197, 8198, 8199, 8200, 8201, 8202, 8232, 8233, 8239, 8287, 12288
    )) <> ''
"""


def initialize() -> None:
    books.initialize()
    with _connection() as db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'reviews'").fetchone():
            return
        db.execute("""
            CREATE TABLE reviews (
                id INTEGER PRIMARY KEY,
                book_description_id INTEGER NOT NULL,
                text TEXT,
                rating INTEGER,
                user_id INTEGER,
                moderation_status TEXT NOT NULL DEFAULT 'New',
                decline_reason TEXT
            )
        """)
        db.execute(f"CREATE INDEX published_reviews ON reviews(book_description_id, id, rating) WHERE {_published}")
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
            f"SELECT id, book_description_id, text, rating, user_id FROM reviews WHERE id = ? AND {_published}",
            (id,),
        ).fetchone()
    if row is None:
        raise KeyError(id)
    return ReviewRecord(*row)


def for_books(ids: list[int], *, include_text: bool) -> list[ReviewRecord]:
    if not ids:
        return []
    fields = "id, book_description_id, text, rating, user_id" if include_text else "id, book_description_id, NULL, rating, NULL"
    records = []
    with _connection() as db:
        for start in range(0, len(ids), 900):
            batch = ids[start:start + 900]
            placeholders = ",".join("?" for _ in batch)
            rows = db.execute(
                f"SELECT {fields} FROM reviews WHERE book_description_id IN ({placeholders}) AND {_published} "
                "ORDER BY book_description_id, id",
                batch,
            )
            records.extend(ReviewRecord(*row) for row in rows)
    return records
