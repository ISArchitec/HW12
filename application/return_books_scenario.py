from application.i_scenario import IScenario
from order import IOrderStorage, IReturnStorage


class ReturnBooksScenario(IScenario):
    def __init__(
        self, orders: IOrderStorage, returns: IReturnStorage, parameters: list[str],
    ):
        if len(parameters) < 3 or any(
            len(value) > 19 or not value.isdecimal() for value in parameters[:2]
        ):
            raise ValueError("Expected a user ID, an order ID and inventory numbers")
        user_id, order_id = int(parameters[0]), int(parameters[1])
        if not all(0 < value < 2**63 for value in (user_id, order_id)):
            raise ValueError("Invalid user ID or order ID")
        self._user_id = user_id
        self._order_id = order_id
        self._inventory_numbers = parameters[2:]
        if any(not number.strip() for number in self._inventory_numbers):
            raise ValueError("Invalid inventory numbers")
        self._orders = orders
        self._returns = returns

    def run(self) -> str:
        order = self._orders.get_order(self._order_id)
        if order is None or order.user_id != self._user_id:
            raise KeyError(self._order_id)
        ret = order.return_(self._inventory_numbers, self._returns)
        return f"Вернуто книг на сумму {ret.total_amount}."
