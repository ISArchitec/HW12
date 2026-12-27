from dataclasses import dataclass
from decimal import Decimal

from book import BookDescription


def _valid_price(price: Decimal | None) -> bool:
    return price is not None and price.is_finite() and price >= 0


@dataclass(init=False, slots=True)
class Offer:
    _id: int
    _book_description: BookDescription | None
    _price: Decimal | None
    _is_actual: bool | None
    _amount: int

    def __init__(
        self, id: int, book_description: BookDescription | None, price: Decimal | None,
        is_actual: bool | None, amount: int = 0,
    ):
        if is_actual and not _valid_price(price):
            raise ValueError("An active offer requires a finite non-negative price")
        self._id = id
        self._book_description = book_description
        self._price = price
        self._is_actual = is_actual
        self._amount = amount

    @property
    def id(self) -> int:
        return self._id

    @property
    def book_description(self) -> BookDescription | None:
        return self._book_description

    @property
    def price(self) -> Decimal | None:
        return self._price

    @property
    def is_actual(self) -> bool | None:
        return self._is_actual

    def get_amount(self) -> int:
        return self._amount

    def set_amount(self, amount: int) -> None:
        self._amount = amount
