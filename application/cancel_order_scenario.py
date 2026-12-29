from application.i_scenario import IScenario
from order import IOrderStorage


class CancelOrderScenario(IScenario):
    def __init__(
        self, orders: IOrderStorage, parameters: list[str],
    ):
        if len(parameters) != 2 or any(
            len(value) > 19 or not value.isdecimal() for value in parameters
        ):
            raise ValueError("Expected a user ID and an order ID")
        user_id, order_id = map(int, parameters)
        if not all(0 < value < 2**63 for value in (user_id, order_id)):
            raise ValueError("Invalid user ID or order ID")
        self._user_id = user_id
        self._order_id = order_id
        self._orders = orders

    def run(self) -> str:
        order = self._orders.get_order(self._order_id)
        if order is None or order.user_id != self._user_id:
            raise KeyError(self._order_id)
        if not order.cancel():
            raise ValueError("Заказ нельзя отменить после отправки")
        return "Заказ отменён."
