from dataclasses import dataclass
from decimal import Decimal

from order.offer import Offer


@dataclass(frozen=True, slots=True)
class OrderItem:
    offer: Offer
    quantity: int

    def __post_init__(self) -> None:
        if self.quantity < 1:
            raise ValueError("An order item requires a positive quantity")

    def get_price(self) -> Decimal:
        price = self.offer.price
        if price is None or not price.is_finite() or price < 0:
            raise ValueError("An order item requires a finite non-negative price")
        return price * self.quantity
