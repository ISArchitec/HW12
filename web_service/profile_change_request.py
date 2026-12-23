import json
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ProfileChangeRequest:
    current_password: str = field(repr=False)
    new_value: str = field(repr=False)

    @classmethod
    def from_json(cls, body: bytes, field_name: str | None) -> "ProfileChangeRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        fields = {"current_password"} if field_name is None else {"current_password", field_name}
        if not isinstance(data, dict) or set(data) != fields:
            raise ValueError("Unexpected profile fields")
        if not all(isinstance(value, str) for value in data.values()):
            raise ValueError("Expected string values")
        return cls(data["current_password"], data[field_name] if field_name is not None else "")
