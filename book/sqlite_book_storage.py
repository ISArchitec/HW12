from dataclasses import asdict

from book.book_description import BookDescription
from book.i_book_storage import IBookStorage
from database import books
from database.book_record import BookRecord


class SQLiteBookStorage(IBookStorage):
    def __init__(self):
        books.initialize()

    def get_book_description(self, id: int) -> BookDescription:
        return BookDescription(**asdict(books.get_book_description(id)))

    def find(self, name: str) -> list[BookDescription]:
        return [BookDescription(**asdict(record)) for record in books.find(name)]

    def save(self, book: BookDescription) -> None:
        books.save(BookRecord(
            id=book.id, seller_id=book.seller_id, title=book.title, author=book.author,
            category=book.category, cover_file_name=book.cover_file_name,
            catalog_id=book.catalog_id, actual_offer_id=book.actual_offer_id,
        ))
