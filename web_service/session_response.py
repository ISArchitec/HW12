import json
from dataclasses import dataclass


@dataclass(frozen=True)
class SessionResponse:
    name: str

    def to_json(self) -> bytes:
        return json.dumps({"name": self.name}, ensure_ascii=False).encode("utf-8")
