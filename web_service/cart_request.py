import json
from dataclasses import dataclass


@dataclass(frozen=True)
class CartRequest:
    book_id: int
    quantity: int

    @classmethod
    def from_json(cls, body: bytes) -> "CartRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"book_id", "quantity"}:
            raise ValueError("Expected book ID and quantity")
        book_id = data["book_id"]
        quantity = data["quantity"]
        if type(book_id) is not int or not 0 < book_id < 2**63:
            raise ValueError("Invalid book ID")
        if type(quantity) is not int or not 0 < quantity < 2**63:
            raise ValueError("Invalid quantity")
        return cls(book_id, quantity)
