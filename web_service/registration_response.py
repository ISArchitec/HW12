import json
from dataclasses import dataclass


@dataclass(frozen=True)
class RegistrationResponse:
    message: str

    def to_json(self) -> bytes:
        return json.dumps({"message": self.message}, ensure_ascii=False).encode("utf-8")
