from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from order.i_return_storage import IReturnStorage


@dataclass(init=False)
class Return:
    _id: int
    _order_id: int
    _total_amount: str
    _storage: "order.IReturnStorage | None"

    def __init__(
        self, id: int, order_id: int, total_amount: str,
        *, storage: "order.IReturnStorage | None" = None,
    ):
        if not 0 <= id < 2**63:
            raise ValueError("Invalid return ID")
        if not 0 < order_id < 2**63:
            raise ValueError("Invalid order ID")
        self._id = id
        self._order_id = order_id
        self._total_amount = total_amount
        self._storage = storage

    @property
    def id(self) -> int:
        return self._id

    @property
    def order_id(self) -> int:
        return self._order_id

    @property
    def total_amount(self) -> str:
        return self._total_amount

    def set_id(self, id: int) -> None:
        self._id = id
