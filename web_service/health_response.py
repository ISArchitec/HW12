import json
from dataclasses import dataclass


@dataclass(frozen=True)
class HealthResponse:
    status: str

    def to_json(self) -> bytes:
        return json.dumps({"status": self.status}, ensure_ascii=False).encode("utf-8")
