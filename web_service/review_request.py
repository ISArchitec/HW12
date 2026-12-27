import json
from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewRequest:
    id: int
    text: str
    rating: int

    @classmethod
    def from_json(cls, body: bytes) -> "ReviewRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if not isinstance(data, dict) or set(data) != {"id", "text", "rating"}:
            raise ValueError("Expected book ID, text and rating")
        if type(data["id"]) is not int or not 0 < data["id"] < 2**63:
            raise ValueError("Invalid book ID")
        if not isinstance(data["text"], str) or not data["text"].strip():
            raise ValueError("Review text is required")
        if type(data["rating"]) is not int or not 1 <= data["rating"] <= 5:
            raise ValueError("Rating must be between 1 and 5")
        return cls(data["id"], data["text"].strip(), data["rating"])
