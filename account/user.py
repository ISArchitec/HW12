from collections.abc import Iterable
from dataclasses import dataclass, field

import account
from book import BookDescription, ModerationStatus, Review
from book.wish_list import WishList
from order import Cart
from support.support_request import SupportRequest


def _valid_wish_list(wish_list: WishList, user_id: int, existing: Iterable[WishList]) -> bool:
    return wish_list.user_id == user_id and all(item.name != wish_list.name for item in existing)


@dataclass(init=False)
class User:
    _name: str
    _id: int
    _password_hash: str | None = field(repr=False, compare=False)
    _storage: "account.IUserStorage | None" = field(repr=False, compare=False)
    _reviews: list[Review] = field(repr=False, compare=False)
    _support_requests: list[SupportRequest] = field(repr=False, compare=False)
    _wish_lists: list[WishList] = field(repr=False, compare=False)
    _cart: Cart | None = field(repr=False, compare=False)

    def __init__(
        self, name: str, id: int, password_hash: str | None = None, *, storage: "account.IUserStorage | None" = None,
        reviews: Iterable[Review] = (), support_requests: Iterable[SupportRequest] = (),
        wish_lists: Iterable[WishList] = (), cart: Cart | None = None,
    ):
        if cart is not None and cart.user_id != id:
            raise ValueError("Invalid cart for user")
        self._cart = cart
        self._storage = storage
        self._reviews = list(reviews)
        self._support_requests = list(support_requests)
        self._wish_lists = []
        self._id = id
        self._name = name
        self._password_hash = password_hash
        for wish_list in wish_lists:
            if not _valid_wish_list(wish_list, self.id, self._wish_lists):
                raise ValueError("Invalid wish list for user")
            self._wish_lists.append(wish_list)

    @property
    def cart(self) -> Cart | None:
        return self._cart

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

    def get_support_requests(self) -> tuple[SupportRequest, ...]:
        return tuple(self._support_requests)

    def add_support_request(self, text: str) -> bool:
        if not text.strip():
            return False
        self._support_requests.append(SupportRequest(0, text.strip(), self.id))
        return True

    def get_wish_lists(self) -> tuple[WishList, ...]:
        return tuple(self._wish_lists)

    def create_wish_list(self, wish_list: WishList) -> bool:
        if not _valid_wish_list(wish_list, self.id, self._wish_lists):
            return False
        self._wish_lists.append(wish_list)
        return True

    def remove(self) -> None:
        if self._storage is None:
            raise RuntimeError("User has no storage")
        self._storage.remove(self)
