import database
from database import _connection
from database.support_request_record import SupportRequestRecord


_fields = "id, text, user_id, answer"


def initialize() -> None:
    database.initialize()
    with _connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS support_requests (
                id INTEGER PRIMARY KEY,
                text TEXT NOT NULL CHECK (length(trim(text)) > 0),
                user_id INTEGER,
                answer TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS support_requests_by_user ON support_requests(user_id, id)")


def get_support_request(id: int) -> SupportRequestRecord:
    with _connection() as db:
        row = db.execute(f"SELECT {_fields} FROM support_requests WHERE id = ?", (id,)).fetchone()
    if row is None:
        raise KeyError(id)
    return SupportRequestRecord(*row)


def get_support_requests() -> list[SupportRequestRecord]:
    with _connection() as db:
        rows = db.execute(f"SELECT {_fields} FROM support_requests ORDER BY id")
        return [SupportRequestRecord(*row) for row in rows]


def for_user(user_id: int) -> list[int]:
    with _connection() as db:
        rows = db.execute("SELECT id FROM support_requests WHERE user_id = ? ORDER BY id", (user_id,))
        return [row[0] for row in rows]


def save(record: SupportRequestRecord) -> int:
    if not 0 <= record.id < 2**63 or not record.text.strip():
        raise ValueError("Invalid support request")
    with _connection() as db:
        if record.id == 0:
            if record.user_id is None or not 0 < record.user_id < 2**63:
                raise ValueError("A new support request requires an author")
            row = db.execute(
                "INSERT INTO support_requests (text, user_id, answer) "
                "SELECT ?, ?, ? WHERE EXISTS (SELECT 1 FROM users WHERE id = ?) RETURNING id",
                (record.text, record.user_id, record.answer, record.user_id),
            ).fetchone()
            if row is None:
                raise KeyError(record.user_id)
            return row[0]

        result = db.execute(
            "UPDATE support_requests SET answer = ? WHERE id = ? AND text = ? AND user_id IS ?",
            (record.answer, record.id, record.text, record.user_id),
        )
        if result.rowcount != 1:
            if db.execute("SELECT 1 FROM support_requests WHERE id = ?", (record.id,)).fetchone():
                raise ValueError("Support request identity changed")
            raise KeyError(record.id)
        return record.id
