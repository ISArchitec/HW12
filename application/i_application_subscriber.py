from collections.abc import Iterable
from typing import Protocol

from book import BookDescription


class IApplicationSubscriber(Protocol):
    def on_books_found(self, books: Iterable[BookDescription]) -> None: ...
