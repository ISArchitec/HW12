from collections.abc import Iterable

import book.i_wish_list_storage
from book.book_description import BookDescription


class WishList:
    def __init__(
        self, name: str, user_id: int, *,
        storage: "book.i_wish_list_storage.IWishListStorage",
        books: Iterable[BookDescription] | None = (),
    ):
        if not name.strip():
            raise ValueError("A wish list requires a name")
        if storage is None:
            raise ValueError("A wish list requires storage")
        self._book_descriptions = []
        book_ids = set()
        if books is not None:
            for book_description in books:
                if book_description.id not in book_ids:
                    self._book_descriptions.append(book_description)
                    book_ids.add(book_description.id)
        self._name = name
        self._user_id = user_id
        self._storage = storage
        self._loaded = books is not None

    def _load(self) -> None:
        if self._loaded:
            return
        loaded = self._storage.get_wish_list(self._user_id, self._name)
        if loaded.user_id != self._user_id or loaded.name != self._name:
            raise ValueError("The loaded wish list has a different identity")
        self._book_descriptions = list(loaded.get_books())
        self._loaded = True

    @property
    def name(self) -> str:
        return self._name

    @property
    def user_id(self) -> int:
        return self._user_id

    def get_books(self) -> Iterable[BookDescription]:
        self._load()
        return tuple(self._book_descriptions)

    def add_book_description(self, book_description: BookDescription) -> None:
        self._load()
        if all(book.id != book_description.id for book in self._book_descriptions):
            self._book_descriptions.append(book_description)

    def remove_book_description(self, book_description: BookDescription) -> None:
        self._load()
        self._book_descriptions = [
            book for book in self._book_descriptions if book.id != book_description.id
        ]

    def remove(self) -> None:
        self._storage.delete(self)
