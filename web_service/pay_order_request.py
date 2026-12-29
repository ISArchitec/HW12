import json
from dataclasses import dataclass


@dataclass(frozen=True)
class PayOrderRequest:
    method: str

    @classmethod
    def from_json(cls, body: bytes) -> "PayOrderRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"method"}:
            raise ValueError("Expected a payment method")
        method = data["method"]
        if not isinstance(method, str) or not method.strip():
            raise ValueError("Invalid payment method")
        return cls(method.strip())
