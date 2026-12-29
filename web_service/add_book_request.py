import json
from dataclasses import dataclass


@dataclass(frozen=True)
class AddBookRequest:
    book_id: int

    @classmethod
    def from_json(cls, body: bytes) -> "AddBookRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"book_id"}:
            raise ValueError("Expected a book ID")
        book_id = data["book_id"]
        if type(book_id) is not int or not 0 < book_id < 2**63:
            raise ValueError("Invalid book ID")
        return cls(book_id)
