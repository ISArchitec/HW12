from dataclasses import dataclass


@dataclass(frozen=True)
class DeliveryRecord:
    id: int
    order_id: int
    status: str


@dataclass(frozen=True)
class PaymentRecord:
    id: int
    order_id: int
    method: str
    amount: str
    status: str


@dataclass(frozen=True)
class ReturnRecord:
    id: int
    order_id: int
    total_amount: str


@dataclass(frozen=True)
class ReturnItemRecord:
    return_id: int
    inventory_number: str
    book_description_id: int
