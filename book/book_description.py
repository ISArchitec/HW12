from collections.abc import Iterable

import book
from book.review import Review


class BookDescription:
    def __init__(
        self, id: int, seller_id: int | None = None, title: str | None = None,
        author: str | None = None, category: str | None = None, cover_file_name: str | None = None,
        catalog_id: int | None = None, actual_offer_id: int | None = None,
        *, reviews: Iterable[Review] = (), storage: "book.IBookStorage | None" = None,
    ):
        self._reviews = list(reviews)
        fields = (seller_id, title, author, category, cover_file_name, catalog_id, actual_offer_id)
        if storage is not None and (self._reviews or any(value is not None for value in fields)):
            raise ValueError("A lazy book description requires only an ID and storage")
        if storage is None and seller_id is None:
            raise ValueError("A loaded book description requires a seller ID")
        self._id = id
        self._storage = storage
        self._seller_id = seller_id
        self._title = title
        self._author = author
        self._category = category
        self._cover_file_name = cover_file_name
        self._catalog_id = catalog_id
        self._actual_offer_id = actual_offer_id

    def _load(self) -> None:
        if self._storage is None or self._seller_id is not None:
            return
        loaded = self._storage.get_book_description(self.id)
        self._seller_id = loaded.seller_id
        self._title = loaded.title
        self._author = loaded.author
        self._category = loaded.category
        self._cover_file_name = loaded.cover_file_name
        self._catalog_id = loaded.catalog_id
        self._actual_offer_id = loaded.actual_offer_id
        self._reviews = list(loaded.get_reviews())
        self._storage = None

    @property
    def id(self) -> int:
        return self._id

    @property
    def seller_id(self) -> int:
        self._load()
        return self._seller_id

    @property
    def title(self) -> str | None:
        self._load()
        return self._title

    @property
    def author(self) -> str | None:
        self._load()
        return self._author

    @property
    def category(self) -> str | None:
        self._load()
        return self._category

    @property
    def cover_file_name(self) -> str | None:
        self._load()
        return self._cover_file_name

    @property
    def catalog_id(self) -> int | None:
        self._load()
        return self._catalog_id

    @property
    def actual_offer_id(self) -> int | None:
        self._load()
        return self._actual_offer_id

    def get_reviews(self) -> Iterable[Review]:
        self._load()
        return tuple(self._reviews)
