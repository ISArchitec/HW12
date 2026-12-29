from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

import book
from book.book_description import BookDescription

if TYPE_CHECKING:
    from catalog.i_catalog_storage import ICatalogStorage


class Catalog:
    def __init__(
        self, id: int, seller_id: int, name: str,
        books: Iterable[BookDescription] | None = (),
        *, storage: "catalog.ICatalogStorage | None" = None,
    ):
        if not 0 <= id < 2**63:
            raise ValueError("Invalid catalog ID")
        if not 0 < seller_id < 2**63:
            raise ValueError("Invalid seller ID")
        if not name.strip():
            raise ValueError("A catalog requires a name")
        self._id = id
        self._seller_id = seller_id
        self._name = name
        self._storage = storage
        self._books = [] if books is None else list(books)

    @property
    def id(self) -> int:
        return self._id

    @property
    def seller_id(self) -> int:
        return self._seller_id

    @property
    def name(self) -> str:
        return self._name

    def get_books(self) -> tuple[BookDescription, ...]:
        return tuple(self._books)

    def add_book(self, book_description: BookDescription) -> None:
        if all(book.id != book_description.id for book in self._books):
            self._books.append(book_description)

    def set_id(self, id: int) -> None:
        self._id = id
