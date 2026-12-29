from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from order.delivery import Delivery


class IDeliveryStorage(Protocol):
    def get_delivery(self, id: int) -> Delivery | None: ...

    def save(self, delivery: Delivery) -> None: ...

    def get_new_deliveries_for_order(self, order_id: int) -> Iterable[Delivery]: ...
