import database
from database import _connection
from database.order_record import OrderItemRecord, OrderRecord


def initialize() -> None:
    database.initialize()
    with _connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL CHECK (user_id > 0),
                status TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                order_id INTEGER NOT NULL,
                offer_id INTEGER NOT NULL CHECK (offer_id > 0),
                quantity INTEGER NOT NULL CHECK (quantity >= 1),
                position INTEGER NOT NULL CHECK (position >= 0),
                PRIMARY KEY (order_id, offer_id),
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (offer_id) REFERENCES offers(id)
            )
        """)


def exists(order_id: int) -> bool:
    with _connection() as db:
        return db.execute("SELECT 1 FROM orders WHERE id = ?", (order_id,)).fetchone() is not None


def get_order(order_id: int) -> OrderRecord | None:
    with _connection() as db:
        row = db.execute("SELECT id, user_id, status FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            return None
        items_rows = db.execute(
            "SELECT offer_id, quantity FROM order_items WHERE order_id = ? ORDER BY position", (order_id,)
        )
        return OrderRecord(
            id=row[0], user_id=row[1], status=row[2],
        ), tuple(OrderItemRecord(*row) for row in items_rows)


def save_order(order_id: int, user_id: int, status: str, items: tuple[OrderItemRecord, ...]) -> int:
    if not 0 <= order_id < 2**63 or not 0 < user_id < 2**63:
        raise ValueError("Invalid order")
    for item in items:
        if not 0 < item.offer_id < 2**63 or not 0 < item.quantity < 2**63:
            raise ValueError("Invalid order item")
    with _connection() as db:
        if db.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone() is None:
            raise KeyError(user_id)
        if order_id == 0:
            row = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM orders").fetchone()
            order_id = row[0]
        db.execute(
            "INSERT INTO orders (id, user_id, status) VALUES (?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET status = excluded.status",
            (order_id, user_id, status),
        )
        db.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
        db.executemany(
            "INSERT INTO order_items (order_id, offer_id, quantity, position) VALUES (?, ?, ?, ?)",
            ((order_id, item.offer_id, item.quantity, position) for position, item in enumerate(items)),
        )
    return order_id


def new_orders() -> tuple[OrderRecord, ...]:
    with _connection() as db:
        rows = db.execute("SELECT id, user_id, status FROM orders WHERE status = 'new' ORDER BY id")
        return tuple(OrderRecord(*row) for row in rows)
