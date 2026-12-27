from dataclasses import dataclass


@dataclass(frozen=True)
class SupportRequestRecord:
    id: int
    text: str
    user_id: int | None
    answer: str | None
