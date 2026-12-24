from dataclasses import dataclass


@dataclass(frozen=True)
class OfferRecord:
    id: int
    book_description_id: int | None
    price: str | None
    is_actual: bool | None
    amount: int
