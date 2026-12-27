from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewRecord:
    id: int
    book_description_id: int
    text: str | None
    rating: int
    user_id: int | None
