import json
from dataclasses import dataclass


@dataclass(frozen=True)
class SupportRequestRequest:
    text: str

    @classmethod
    def from_json(cls, body: bytes) -> "SupportRequestRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"text"}:
            raise ValueError("Expected support request text")
        text = data["text"]
        if type(text) is not str or not text.strip():
            raise ValueError("A support request requires text")
        return cls(text)
