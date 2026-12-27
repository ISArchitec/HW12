from dataclasses import dataclass


@dataclass(frozen=True)
class WishListRecord:
    user_id: int
    name: str
    book_description_ids: tuple[int, ...] | None = None
