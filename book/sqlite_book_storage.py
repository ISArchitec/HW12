from dataclasses import asdict

from book.book_description import BookDescription
from book.i_book_storage import IBookStorage
from book.sqlite_review_storage import SQLiteReviewStorage
from database import books, images
from database.book_record import BookRecord


class SQLiteBookStorage(IBookStorage):
    def __init__(self, review_storage: SQLiteReviewStorage | None = None):
        self._reviews = review_storage if review_storage is not None else SQLiteReviewStorage()

    def get_book_description(self, id: int) -> BookDescription:
        record = books.get_book_description(id)
        reviews = self._reviews._for_books([id])
        return BookDescription(**asdict(record), reviews=reviews.get(id, ()))

    def find(self, name: str) -> list[BookDescription]:
        records = books.find(name)
        reviews = self._reviews._for_books([record.id for record in records])
        return [BookDescription(**asdict(record), reviews=reviews.get(record.id, ())) for record in records]

    def save(self, book: BookDescription) -> None:
        books.save(BookRecord(
            id=book.id, seller_id=book.seller_id, title=book.title, author=book.author,
            category=book.category, cover_file_name=book.cover_file_name,
            catalog_id=book.catalog_id, actual_offer_id=book.actual_offer_id,
        ))


_initialize_images = images.initialize
_load_image = images.get_image
