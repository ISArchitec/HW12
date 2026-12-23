import json
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ProfileChangeRequest:
    current_password: str = field(repr=False)
    new_value: str = field(repr=False)

    @classmethod
    def from_json(cls, body: bytes, field_name: str) -> "ProfileChangeRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if not isinstance(data, dict) or set(data) != {"current_password", field_name}:
            raise ValueError("Expected current password and new value")
        if not all(isinstance(value, str) for value in data.values()):
            raise ValueError("Expected string values")
        return cls(data["current_password"], data[field_name])
