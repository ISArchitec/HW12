from collections.abc import Iterable
from typing import Protocol

from book import BookDescription, Review
from book.wish_list import WishList
from order import Offer


class IApplicationSubscriber(Protocol):
    def on_books_found(self, books: Iterable[BookDescription]) -> None: ...

    def on_book_opened(self, item: Offer | BookDescription) -> None: ...

    def on_own_reviews_found(self, reviews: Iterable[Review]) -> None: ...

    def on_wish_lists_found(self, wish_lists: Iterable[WishList]) -> None: ...
