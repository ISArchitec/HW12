import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class BookDetailsResponse:
    id: int
    title: str | None
    author: str | None
    category: str | None
    cover_file_name: str | None
    price: str | None
    has_offer: bool
    reviews: tuple[dict[str, int | str], ...]

    def to_json(self) -> bytes:
        return json.dumps(asdict(self), ensure_ascii=False).encode("utf-8")
