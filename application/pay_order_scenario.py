from application.i_scenario import IScenario
from order import IOrderStorage
from payment import IPaymentStorage, Payment, PaymentFactory


class PayOrderScenario(IScenario):
    def __init__(
        self, orders: IOrderStorage, payments: IPaymentStorage, parameters: list[str],
    ):
        if len(parameters) != 3 or any(
            len(value) > 19 or not value.isdecimal() for value in parameters[:2]
        ):
            raise ValueError("Expected a user ID, an order ID and a payment method")
        user_id, order_id = int(parameters[0]), int(parameters[1])
        if not all(0 < value < 2**63 for value in (user_id, order_id)):
            raise ValueError("Invalid user ID or order ID")
        self._user_id = user_id
        self._order_id = order_id
        self._method = parameters[2]
        self._orders = orders
        self._payments = payments

    def run(self) -> str:
        order = self._orders.get_order(self._order_id)
        if order is None or order.user_id != self._user_id:
            raise KeyError(self._order_id)
        if order.status != "new":
            raise ValueError("Заказ нельзя оплатить повторно")
        method = PaymentFactory.get_payment_method(self._method)
        method.pay(method.get_form(), order.get_price())
        payment = Payment(0, order.id, self._method, order.get_price())
        self._payments.save(payment)
        return f"Заказ оплачен на сумму {order.get_price()}."
