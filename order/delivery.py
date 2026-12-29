from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from order.i_delivery_storage import IDeliveryStorage


@dataclass(init=False)
class Delivery:
    _id: int
    _order_id: int
    _status: str
    _storage: "order.IDeliveryStorage | None"

    def __init__(
        self, id: int, order_id: int, status: str = "new",
        *, storage: "order.IDeliveryStorage | None" = None,
    ):
        if not 0 <= id < 2**63:
            raise ValueError("Invalid delivery ID")
        if not 0 < order_id < 2**63:
            raise ValueError("Invalid order ID")
        self._id = id
        self._order_id = order_id
        self._status = status
        self._storage = storage

    @property
    def id(self) -> int:
        return self._id

    @property
    def order_id(self) -> int:
        return self._order_id

    @property
    def status(self) -> str:
        return self._status

    def check(self) -> None:
        if self._status != "new":
            raise ValueError("Only a new delivery can be checked")
        self._status = "checked"
        if self._storage is not None:
            self._storage.save(self)

    def set_id(self, id: int) -> None:
        self._id = id
