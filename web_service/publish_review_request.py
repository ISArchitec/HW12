import json
from dataclasses import dataclass


@dataclass(frozen=True)
class PublishReviewRequest:
    book_id: int
    text: str

    @classmethod
    def from_json(cls, body: bytes) -> "PublishReviewRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"book_id", "text"}:
            raise ValueError("Expected a book ID and a review text")
        book_id = data["book_id"]
        text = data["text"]
        if type(book_id) is not int or not 0 < book_id < 2**63:
            raise ValueError("Invalid book ID")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Invalid review text")
        return cls(book_id, text.strip())
