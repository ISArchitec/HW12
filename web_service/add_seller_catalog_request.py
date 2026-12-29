import json
from dataclasses import dataclass


@dataclass(frozen=True)
class AddSellerCatalogRequest:
    name: str

    @classmethod
    def from_json(cls, body: bytes) -> "AddSellerCatalogRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"name"}:
            raise ValueError("Expected a catalog name")
        name = data["name"]
        if not isinstance(name, str):
            raise ValueError("Invalid catalog name")
        return cls(name)
