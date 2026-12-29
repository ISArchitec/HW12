import database
from database import _connection
from database.delivery_record import DeliveryRecord, PaymentRecord, ReturnItemRecord, ReturnRecord


def initialize() -> None:
    database.initialize()
    with _connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS deliveries (
                id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL CHECK (order_id > 0),
                status TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL CHECK (order_id > 0),
                method TEXT NOT NULL,
                amount TEXT NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS returns (
                id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL CHECK (order_id > 0),
                total_amount TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS return_items (
                return_id INTEGER NOT NULL,
                inventory_number TEXT NOT NULL,
                book_description_id INTEGER NOT NULL CHECK (book_description_id > 0),
                PRIMARY KEY (return_id, inventory_number),
                FOREIGN KEY (return_id) REFERENCES returns(id) ON DELETE CASCADE
            )
        """)


def get_delivery(delivery_id: int) -> DeliveryRecord | None:
    with _connection() as db:
        row = db.execute("SELECT id, order_id, status FROM deliveries WHERE id = ?", (delivery_id,)).fetchone()
        return DeliveryRecord(*row) if row is not None else None


def deliveries_for_order(order_id: int) -> tuple[DeliveryRecord, ...]:
    with _connection() as db:
        rows = db.execute(
            "SELECT id, order_id, status FROM deliveries WHERE order_id = ? ORDER BY id", (order_id,)
        )
        return tuple(DeliveryRecord(*row) for row in rows)


def save_delivery(delivery_id: int, order_id: int, status: str) -> None:
    if not 0 <= delivery_id < 2**63 or not 0 < order_id < 2**63:
        raise ValueError("Invalid delivery")
    with _connection() as db:
        if db.execute("SELECT 1 FROM orders WHERE id = ?", (order_id,)).fetchone() is None:
            raise KeyError(order_id)
        if delivery_id == 0:
            row = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM deliveries").fetchone()
            delivery_id = row[0]
        db.execute(
            "INSERT INTO deliveries (id, order_id, status) VALUES (?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET status = excluded.status",
            (delivery_id, order_id, status),
        )


def get_payment(payment_id: int) -> PaymentRecord | None:
    with _connection() as db:
        row = db.execute(
            "SELECT id, order_id, method, amount, status FROM payments WHERE id = ?", (payment_id,)
        ).fetchone()
        return PaymentRecord(*row) if row is not None else None


def save_payment(payment_id: int, order_id: int, method: str, amount: str, status: str) -> int:
    if not 0 <= payment_id < 2**63 or not 0 < order_id < 2**63:
        raise ValueError("Invalid payment")
    with _connection() as db:
        if db.execute("SELECT 1 FROM orders WHERE id = ?", (order_id,)).fetchone() is None:
            raise KeyError(order_id)
        if payment_id == 0:
            row = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM payments").fetchone()
            payment_id = row[0]
        db.execute(
            "INSERT INTO payments (id, order_id, method, amount, status) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET status = excluded.status",
            (payment_id, order_id, method, amount, status),
        )
    return payment_id


def get_return(return_id: int) -> ReturnRecord | None:
    with _connection() as db:
        row = db.execute("SELECT id, order_id, total_amount FROM returns WHERE id = ?", (return_id,)).fetchone()
        return ReturnRecord(*row) if row is not None else None


def save_return(return_id: int, order_id: int, total_amount: str, items: tuple[ReturnItemRecord, ...]) -> int:
    if not 0 <= return_id < 2**63 or not 0 < order_id < 2**63:
        raise ValueError("Invalid return")
    with _connection() as db:
        if db.execute("SELECT 1 FROM orders WHERE id = ?", (order_id,)).fetchone() is None:
            raise KeyError(order_id)
        if return_id == 0:
            row = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM returns").fetchone()
            return_id = row[0]
        db.execute(
            "INSERT INTO returns (id, order_id, total_amount) VALUES (?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET total_amount = excluded.total_amount",
            (return_id, order_id, total_amount),
        )
        db.execute("DELETE FROM return_items WHERE return_id = ?", (return_id,))
        db.executemany(
            "INSERT INTO return_items (return_id, inventory_number, book_description_id) VALUES (?, ?, ?)",
            ((return_id, item.inventory_number, item.book_description_id) for item in items),
        )
    return return_id
