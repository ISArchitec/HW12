from decimal import Decimal

from payment.i_payment_method import IPaymentMethod


class CreditCardPayment:
    def get_form(self) -> str:
        return "credit_card"

    def pay(self, form: str, amount: Decimal) -> None:
        if not form or not form.strip():
            raise ValueError("Payment form is required")
        if amount is None or not amount.is_finite() or amount <= 0:
            raise ValueError("Amount must be positive")


class PurchaseOrderPayment:
    def get_form(self) -> str:
        return "purchase_order"

    def pay(self, form: str, amount: Decimal) -> None:
        if not form or not form.strip():
            raise ValueError("Purchase order is required")
        if amount is None or not amount.is_finite() or amount <= 0:
            raise ValueError("Amount must be positive")


class PaymentFactory:
    _methods = {
        "credit_card": CreditCardPayment(),
        "purchase_order": PurchaseOrderPayment(),
    }

    @classmethod
    def get_payment_method(cls, name: str) -> IPaymentMethod:
        method = cls._methods.get(name)
        if method is None:
            raise ValueError("Unknown payment method")
        return method
