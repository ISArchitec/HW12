import json
from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorResponse:
    error: str

    def to_json(self) -> bytes:
        return json.dumps({"error": self.error}, ensure_ascii=False).encode("utf-8")
