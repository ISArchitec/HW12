from collections.abc import Iterable
from dataclasses import dataclass, field

import account
from book import BookDescription, ModerationStatus, Review


@dataclass(init=False)
class User:
    _name: str
    _id: int
    _password_hash: str | None = field(repr=False, compare=False)
    _storage: "account.IUserStorage | None" = field(repr=False, compare=False)
    _reviews: list[Review] = field(repr=False, compare=False)

    def __init__(
        self, name: str, id: int, password_hash: str | None = None, *, storage: "account.IUserStorage | None" = None,
        reviews: Iterable[Review] = (),
    ):
        self._storage = storage
        self._reviews = list(reviews)
        self._id = id
        self._name = name
        self._password_hash = password_hash

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = value

    @property
    def password_hash(self) -> str | None:
        return self._password_hash

    @password_hash.setter
    def password_hash(self, value: str) -> None:
        self._password_hash = value

    def get_reviews(self) -> tuple[Review, ...]:
        return tuple(self._reviews)

    def add_review(self, text: str, rating: int, book_description: BookDescription) -> bool:
        if not text.strip() or not 1 <= rating <= 5:
            return False
        review = Review(
            0, text.strip(), rating, self.id, ModerationStatus.NEW, book_description_id=book_description.id
        )
        self._reviews.append(review)
        return True

    def remove(self) -> None:
        if self._storage is None:
            raise RuntimeError("User has no storage")
        self._storage.remove(self)
