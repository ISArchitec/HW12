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

    def to_json(self) -> bytes:
        return json.dumps(asdict(self), ensure_ascii=False).encode("utf-8")
