from application.i_scenario import IScenario
from order import IDeliveryStorage, IOrderStorage


class CheckOrderScenario(IScenario):
    def __init__(
        self, orders: IOrderStorage, deliveries: IDeliveryStorage, parameters: list[str],
    ):
        if len(parameters) != 2 or any(
            len(value) > 19 or not value.isdecimal() for value in parameters
        ):
            raise ValueError("Expected a manager ID and an order ID")
        manager_id, order_id = map(int, parameters)
        if not all(0 < value < 2**63 for value in (manager_id, order_id)):
            raise ValueError("Invalid manager ID or order ID")
        self._manager_id = manager_id
        self._order_id = order_id
        self._orders = orders
        self._deliveries = deliveries

    def run(self) -> str:
        order = self._orders.get_order(self._order_id)
        if order is None:
            raise KeyError(self._order_id)
        new_deliveries = list(self._deliveries.get_new_deliveries_for_order(self._order_id))
        if not new_deliveries:
            raise ValueError("Для заказа нет новых доставок")
        for delivery in new_deliveries:
            delivery.check()
        return "Заказ передан в доставку."
