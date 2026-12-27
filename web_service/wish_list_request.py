import json
from dataclasses import dataclass


@dataclass(frozen=True)
class WishListRequest:
    action: str
    name: str
    book_id: int | None = None

    @classmethod
    def from_json(cls, body: bytes) -> "WishListRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict:
            raise ValueError("Expected a JSON object")
        action = data.get("action")
        if type(action) is not str or action not in ("create", "add", "remove_book", "delete"):
            raise ValueError("Invalid wish list action")
        fields = {"action", "name", "book_id"} if action in ("add", "remove_book") else {"action", "name"}
        if set(data) != fields or type(data["name"]) is not str or not data["name"].strip():
            raise ValueError("Invalid wish list name or fields")
        if "book_id" in fields:
            book_id = data["book_id"]
            if type(book_id) is not int or not 0 < book_id < 2**63:
                raise ValueError("Invalid book ID")
            return cls(action, data["name"], book_id)
        return cls(action, data["name"])
