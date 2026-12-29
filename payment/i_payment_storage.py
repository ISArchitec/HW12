from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from payment.payment import Payment


class IPaymentStorage(Protocol):
    def get_payment(self, id: int) -> Payment | None: ...

    def save(self, payment: Payment) -> None: ...
