import json
from dataclasses import dataclass


@dataclass(frozen=True)
class BookSearchResponse:
    books: tuple[dict[str, int | float | str | None], ...]

    def to_json(self) -> bytes:
        return json.dumps({"books": self.books}, ensure_ascii=False).encode("utf-8")
