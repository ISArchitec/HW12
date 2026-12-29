from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

import order
from order.order_item import OrderItem
from order.return_ import Return

if TYPE_CHECKING:
    from order.i_order_storage import IOrderStorage
    from order.i_return_storage import IReturnStorage


class OrderStatus:
    NEW = "new"
    CANCELLED = "cancelled"
    SENT = "sent"
    DELIVERED = "delivered"
    LOST = "lost"


@dataclass(init=False)
class Order:
    _id: int
    _user_id: int
    _items: list[OrderItem]
    _status: str
    _storage: "order.IOrderStorage | None"

    def __init__(
        self, id: int, user_id: int,
        items: Iterable[OrderItem] | None = (),
        status: str = OrderStatus.NEW,
        *, storage: "order.IOrderStorage | None" = None,
    ):
        if not 0 <= id < 2**63:
            raise ValueError("Invalid order ID")
        if not 0 < user_id < 2**63:
            raise ValueError("Invalid user ID")
        self._id = id
        self._user_id = user_id
        self._status = status
        self._storage = storage
        self._items = [] if items is None else list(items)

    @property
    def id(self) -> int:
        return self._id

    @property
    def user_id(self) -> int:
        return self._user_id

    @property
    def status(self) -> str:
        return self._status

    def get_items(self) -> tuple[OrderItem, ...]:
        return tuple(self._items)

    def get_price(self) -> Decimal:
        return sum((item.get_price() for item in self._items), Decimal("0"))

    def cancel(self) -> bool:
        if self._status in (
            OrderStatus.SENT, OrderStatus.DELIVERED, OrderStatus.LOST, OrderStatus.CANCELLED,
        ):
            return False
        self._status = OrderStatus.CANCELLED
        if self._storage is not None:
            self._storage.save(self)
        return True

    def return_(self, inventory_numbers: Iterable[str], return_storage: "order.IReturnStorage") -> Return:
        numbers = tuple(number.strip() for number in inventory_numbers)
        if not numbers or any(not number for number in numbers):
            raise ValueError("A return requires inventory numbers")
        if self._status in (OrderStatus.SENT, OrderStatus.DELIVERED, OrderStatus.LOST, OrderStatus.CANCELLED):
            raise ValueError("Only a non-shipped order can be returned")
        total = format(self.get_price(), "f")
        return_ = Return(0, self._id, total, storage=return_storage)
        return_storage.save(return_)
        return return_

    def set_id(self, id: int) -> None:
        self._id = id
