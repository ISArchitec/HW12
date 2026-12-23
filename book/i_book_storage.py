from collections.abc import Iterable
from typing import Protocol

from book.book_description import BookDescription


class IBookStorage(Protocol):
    def get_book_description(self, id: int) -> BookDescription: ...

    def find(self, name: str) -> Iterable[BookDescription]: ...

    def save(self, book: BookDescription) -> None: ...
