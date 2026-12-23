import json
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RegistrationRequest:
    name: str
    password: str = field(repr=False)

    @classmethod
    def from_json(cls, body: bytes) -> "RegistrationRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
        name, password = data.get("name"), data.get("password")
        if not isinstance(name, str) or not isinstance(password, str):
            raise ValueError("Expected name and password strings")
        return cls(name, password)
