import database
from database import _connection, books, offers
from database.cart_item_record import CartItemRecord
from database.cart_record import CartRecord


def initialize() -> None:
    database.initialize()
    books.initialize()
    offers.initialize()
    with _connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS carts (
                user_id INTEGER PRIMARY KEY CHECK (user_id > 0),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS cart_items (
                user_id INTEGER NOT NULL,
                offer_id INTEGER NOT NULL CHECK (offer_id > 0),
                quantity INTEGER NOT NULL CHECK (quantity >= 1),
                position INTEGER NOT NULL CHECK (position >= 0),
                PRIMARY KEY (user_id, offer_id),
                UNIQUE (user_id, position),
                FOREIGN KEY (user_id) REFERENCES carts(user_id) ON DELETE CASCADE,
                FOREIGN KEY (offer_id) REFERENCES offers(id)
            )
        """)


def exists(user_id: int) -> bool:
    with _connection() as db:
        return db.execute("SELECT 1 FROM carts WHERE user_id = ?", (user_id,)).fetchone() is not None


def get_cart(user_id: int) -> CartRecord | None:
    with database.atomic(write=False):
        with _connection() as db:
            if db.execute("SELECT 1 FROM carts WHERE user_id = ?", (user_id,)).fetchone() is None:
                return None
            rows = db.execute(
                "SELECT offer_id, quantity FROM cart_items WHERE user_id = ? ORDER BY position", (user_id,)
            )
            return CartRecord(user_id, tuple(CartItemRecord(*row) for row in rows))


def save(record: CartRecord) -> None:
    if not 0 < record.user_id < 2**63:
        raise ValueError("Invalid cart owner")
    offer_ids = [item.offer_id for item in record.items]
    if len(set(offer_ids)) != len(offer_ids):
        raise ValueError("Duplicate offers in cart")
    for item in record.items:
        if not 0 < item.offer_id < 2**63 or not 0 < item.quantity < 2**63:
            raise ValueError("Invalid cart item")

    with database.atomic(write=True):
        with _connection() as db:
            if db.execute("SELECT 1 FROM users WHERE id = ?", (record.user_id,)).fetchone() is None:
                raise KeyError(record.user_id)
            existing_ids = set()
            for start in range(0, len(offer_ids), 900):
                batch = offer_ids[start:start + 900]
                placeholders = ",".join("?" for _ in batch)
                rows = db.execute(f"SELECT id FROM offers WHERE id IN ({placeholders})", batch)
                existing_ids.update(row[0] for row in rows)
            for offer_id in offer_ids:
                if offer_id not in existing_ids:
                    raise KeyError(offer_id)
            db.execute("INSERT INTO carts (user_id) VALUES (?) ON CONFLICT(user_id) DO NOTHING", (record.user_id,))
            db.execute("DELETE FROM cart_items WHERE user_id = ?", (record.user_id,))
            db.executemany(
                "INSERT INTO cart_items (user_id, offer_id, quantity, position) VALUES (?, ?, ?, ?)",
                ((record.user_id, item.offer_id, item.quantity, position)
                 for position, item in enumerate(record.items)),
            )
