import json
from dataclasses import dataclass


@dataclass(frozen=True)
class BookSearchRequest:
    name: str

    @classmethod
    def from_json(cls, body: bytes) -> "BookSearchRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if not isinstance(data, dict) or set(data) != {"name"} or not isinstance(data["name"], str):
            raise ValueError("Expected a search string")
        return cls(data["name"])
