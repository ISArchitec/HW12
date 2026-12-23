from collections.abc import Iterable

from application import IApplicationSubscriber
from book import BookDescription
from web_service.book_search_response import BookSearchResponse


class ApplicationSubscriber(IApplicationSubscriber):
    def __init__(self):
        self._book_search_response = BookSearchResponse(())

    @property
    def book_search_response(self) -> BookSearchResponse:
        return self._book_search_response

    def on_books_found(self, books: Iterable[BookDescription]) -> None:
        self._book_search_response = BookSearchResponse(tuple(
            {"id": book.id, "title": book.title, "author": book.author, "category": book.category}
            for book in books
        ))
