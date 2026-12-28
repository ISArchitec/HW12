from dataclasses import astuple
from os import environ

from database import _connection
from database.offer_record import OfferRecord


def initialize() -> None:
    with _connection() as db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS offers (
                id INTEGER PRIMARY KEY,
                book_description_id INTEGER,
                price TEXT,
                is_actual INTEGER,
                amount INTEGER NOT NULL
            )
        """)
        if "HW12_SEED_DEMO_DATA" not in environ or db.execute("SELECT 1 FROM offers LIMIT 1").fetchone():
            return
        reserved_ids = {
            row[0] for row in db.execute("SELECT actual_offer_id FROM book_descriptions WHERE actual_offer_id IS NOT NULL")
        }
        offer_id = 1
        for book_id, title, price, amount in (
            (1, "Война и мир", "799.90", 5),
            (3, "Преступление и наказание", "549.00", 3),
            (4, "Капитанская дочка", "349.50", 8),
        ):
            while offer_id in reserved_ids:
                offer_id += 1
            result = db.execute(
                "UPDATE book_descriptions SET actual_offer_id = ? "
                "WHERE id = ? AND seller_id = 0 AND title = ? AND actual_offer_id IS NULL",
                (offer_id, book_id, title),
            )
            if result.rowcount:
                db.execute(
                    "INSERT INTO offers (id, book_description_id, price, is_actual, amount) VALUES (?, ?, ?, 1, ?)",
                    (offer_id, book_id, price, amount),
                )
                offer_id += 1


def get_offer(id: int) -> OfferRecord:
    with _connection() as db:
        row = db.execute(
            "SELECT id, book_description_id, price, is_actual, amount FROM offers WHERE id = ?", (id,)
        ).fetchone()
    if row is None:
        raise KeyError(id)
    offer_id, book_id, price, actual, amount = row
    return OfferRecord(offer_id, book_id, price, bool(actual) if actual is not None else None, amount)


def save(record: OfferRecord) -> None:
    with _connection() as db:
        db.execute(
            """
            INSERT INTO offers (id, book_description_id, price, is_actual, amount) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                book_description_id = excluded.book_description_id, price = excluded.price,
                is_actual = excluded.is_actual, amount = excluded.amount
            """,
            astuple(record),
        )
