from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from payment.i_payment_storage import IPaymentStorage


@dataclass(init=False)
class Payment:
    _id: int
    _order_id: int
    _method: str
    _amount: Decimal
    _status: str
    _storage: "payment.IPaymentStorage | None"

    def __init__(
        self, id: int, order_id: int, method: str, amount: Decimal,
        status: str = "paid", *, storage: "payment.IPaymentStorage | None" = None,
    ):
        if not 0 <= id < 2**63:
            raise ValueError("Invalid payment ID")
        if not 0 < order_id < 2**63:
            raise ValueError("Invalid order ID")
        if amount is None or not amount.is_finite() or amount < 0:
            raise ValueError("Invalid amount")
        self._id = id
        self._order_id = order_id
        self._method = method
        self._amount = amount
        self._status = status
        self._storage = storage

    @property
    def id(self) -> int:
        return self._id

    @property
    def order_id(self) -> int:
        return self._order_id

    @property
    def method(self) -> str:
        return self._method

    @property
    def amount(self) -> Decimal:
        return self._amount

    @property
    def status(self) -> str:
        return self._status

    def set_id(self, id: int) -> None:
        self._id = id
