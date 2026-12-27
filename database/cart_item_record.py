from dataclasses import dataclass


@dataclass(frozen=True)
class CartItemRecord:
    offer_id: int
    quantity: int
