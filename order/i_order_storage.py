from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from order.order import Order


class IOrderStorage(Protocol):
    def get_order(self, id: int) -> Order | None: ...

    def save(self, order: Order) -> None: ...

    def get_new_orders(self) -> Iterable[Order]: ...
