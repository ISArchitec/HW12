import database
from database import _connection
from database.catalog_record import CatalogBookRecord, CatalogRecord, ProfessionalReviewRecord, SellerRecord


def initialize() -> None:
    database.initialize()
    with _connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS sellers (
                id INTEGER PRIMARY KEY CHECK (id > 0),
                FOREIGN KEY (id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS catalogs (
                id INTEGER PRIMARY KEY,
                seller_id INTEGER NOT NULL CHECK (seller_id > 0),
                name TEXT NOT NULL,
                FOREIGN KEY (seller_id) REFERENCES sellers(id) ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS catalog_books (
                catalog_id INTEGER NOT NULL,
                book_description_id INTEGER NOT NULL CHECK (book_description_id > 0),
                PRIMARY KEY (catalog_id, book_description_id),
                FOREIGN KEY (catalog_id) REFERENCES catalogs(id) ON DELETE CASCADE,
                FOREIGN KEY (book_description_id) REFERENCES book_descriptions(id)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS professional_reviews (
                id INTEGER PRIMARY KEY,
                book_description_id INTEGER NOT NULL CHECK (book_description_id > 0),
                reviewer_id INTEGER NOT NULL CHECK (reviewer_id > 0),
                text TEXT NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (book_description_id) REFERENCES book_descriptions(id),
                FOREIGN KEY (reviewer_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)


def get_seller(seller_id: int) -> SellerRecord | None:
    with _connection() as db:
        row = db.execute("SELECT id FROM sellers WHERE id = ?", (seller_id,)).fetchone()
        return SellerRecord(*row) if row is not None else None


def save_seller(seller_id: int) -> None:
    if not 0 < seller_id < 2**63:
        raise ValueError("Invalid seller")
    with _connection() as db:
        if db.execute("SELECT 1 FROM users WHERE id = ?", (seller_id,)).fetchone() is None:
            raise KeyError(seller_id)
        db.execute("INSERT INTO sellers (id) VALUES (?) ON CONFLICT(id) DO NOTHING", (seller_id,))


def get_catalog(catalog_id: int) -> CatalogRecord | None:
    with _connection() as db:
        row = db.execute("SELECT id, seller_id, name FROM catalogs WHERE id = ?", (catalog_id,)).fetchone()
        return CatalogRecord(*row) if row is not None else None


def get_catalog_books(catalog_id: int) -> tuple[int, ...]:
    with _connection() as db:
        rows = db.execute(
            "SELECT book_description_id FROM catalog_books WHERE catalog_id = ? ORDER BY book_description_id",
            (catalog_id,),
        )
        return tuple(book_description_id for (book_description_id,) in rows)


def catalogs_for_seller(seller_id: int) -> tuple[CatalogRecord, ...]:
    with _connection() as db:
        rows = db.execute("SELECT id, seller_id, name FROM catalogs WHERE seller_id = ? ORDER BY id", (seller_id,))
        return tuple(CatalogRecord(*row) for row in rows)


def save_catalog(catalog_id: int, seller_id: int, name: str, book_ids: tuple[int, ...]) -> int:
    if not 0 <= catalog_id < 2**63 or not 0 < seller_id < 2**63 or not name.strip():
        raise ValueError("Invalid catalog")
    with _connection() as db:
        if db.execute("SELECT 1 FROM sellers WHERE id = ?", (seller_id,)).fetchone() is None:
            raise KeyError(seller_id)
        if catalog_id == 0:
            row = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM catalogs").fetchone()
            catalog_id = row[0]
        db.execute(
            "INSERT INTO catalogs (id, seller_id, name) VALUES (?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET name = excluded.name",
            (catalog_id, seller_id, name),
        )
        db.execute("DELETE FROM catalog_books WHERE catalog_id = ?", (catalog_id,))
        db.executemany(
            "INSERT INTO catalog_books (catalog_id, book_description_id) VALUES (?, ?)",
            ((catalog_id, book_id) for book_id in book_ids),
        )
    return catalog_id


def get_professional_review(review_id: int) -> ProfessionalReviewRecord | None:
    with _connection() as db:
        row = db.execute(
            "SELECT id, book_description_id, reviewer_id, text, status FROM professional_reviews WHERE id = ?",
            (review_id,),
        ).fetchone()
        return ProfessionalReviewRecord(*row) if row is not None else None


def pending_professional_reviews(reviewer_id: int) -> tuple[ProfessionalReviewRecord, ...]:
    with _connection() as db:
        rows = db.execute(
            "SELECT id, book_description_id, reviewer_id, text, status FROM professional_reviews "
            "WHERE reviewer_id = ? AND status = 'New' ORDER BY id",
            (reviewer_id,),
        )
        return tuple(ProfessionalReviewRecord(*row) for row in rows)


def save_professional_review(review_id: int, book_description_id: int, reviewer_id: int, text: str, status: str) -> int:
    if not 0 <= review_id < 2**63 or not text.strip():
        raise ValueError("Invalid professional review")
    with _connection() as db:
        if review_id == 0:
            row = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM professional_reviews").fetchone()
            review_id = row[0]
        db.execute(
            "INSERT INTO professional_reviews (id, book_description_id, reviewer_id, text, status) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET text = excluded.text, status = excluded.status",
            (review_id, book_description_id, reviewer_id, text, status),
        )
    return review_id
