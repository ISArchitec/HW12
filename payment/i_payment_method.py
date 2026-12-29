from decimal import Decimal
from typing import Protocol


class IPaymentMethod(Protocol):
    def get_form(self) -> str: ...

    def pay(self, form: str, amount: Decimal) -> None: ...
