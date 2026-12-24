import json
from dataclasses import dataclass


@dataclass(frozen=True)
class BookDetailsRequest:
    id: int

    @classmethod
    def from_json(cls, body: bytes) -> "BookDetailsRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if not isinstance(data, dict) or set(data) != {"id"} or type(data["id"]) is not int:
            raise ValueError("Expected an integer book ID")
        if not 0 < data["id"] < 2**63:
            raise ValueError("Invalid book ID")
        return cls(data["id"])
