from dataclasses import dataclass


@dataclass(frozen=True)
class OrderRecord:
    id: int
    user_id: int
    status: str


@dataclass(frozen=True)
class OrderItemRecord:
    order_id: int
    offer_id: int
    quantity: int
