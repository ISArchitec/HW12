from dataclasses import dataclass

from database.cart_item_record import CartItemRecord


@dataclass(frozen=True)
class CartRecord:
    user_id: int
    items: tuple[CartItemRecord, ...]
