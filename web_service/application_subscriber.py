from collections.abc import Iterable

from application import IApplicationSubscriber
from book import BookDescription
from order import Offer
from web_service.book_details_response import BookDetailsResponse
from web_service.book_search_response import BookSearchResponse


class ApplicationSubscriber(IApplicationSubscriber):
    def __init__(self):
        self._book_search_response = BookSearchResponse(())
        self._book_details_response: BookDetailsResponse | None = None

    @property
    def book_search_response(self) -> BookSearchResponse:
        return self._book_search_response

    def on_books_found(self, books: Iterable[BookDescription]) -> None:
        self._book_search_response = BookSearchResponse(tuple(
            {"id": book.id, "title": book.title, "author": book.author, "category": book.category}
            for book in books
        ))

    @property
    def book_details_response(self) -> BookDetailsResponse:
        if self._book_details_response is None:
            raise RuntimeError("No book has been opened")
        return self._book_details_response

    def on_book_opened(self, item: Offer | BookDescription) -> None:
        price = None
        if isinstance(item, Offer):
            book = item.book_description
            if book is None:
                raise ValueError("An offer must reference a book to open its details")
            if item.price is not None:
                price = format(item.price, "f")
        else:
            book = item
        self._book_details_response = BookDetailsResponse(
            book.id, book.title, book.author, book.category, book.cover_file_name, price
        )
