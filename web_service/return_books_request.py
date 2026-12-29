import json
from dataclasses import dataclass


@dataclass(frozen=True)
class ReturnBooksRequest:
    inventory_numbers: tuple[str, ...]

    @classmethod
    def from_json(cls, body: bytes) -> "ReturnBooksRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"inventory_numbers"}:
            raise ValueError("Expected inventory numbers")
        numbers = data["inventory_numbers"]
        if type(numbers) is not list or not all(isinstance(n, str) and n.strip() for n in numbers):
            raise ValueError("Invalid inventory numbers")
        return cls(tuple(n.strip() for n in numbers))
