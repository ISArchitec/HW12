from account import IUserStorage
from application.i_scenario import IScenario
from order import Cart, IOrderStorage


class CreateOrderScenario(IScenario):
    def __init__(
        self, users: IUserStorage, orders: IOrderStorage, parameters: list[str],
    ):
        if len(parameters) != 1 or len(parameters[0]) > 19 or not parameters[0].isdecimal():
            raise ValueError("Expected a user ID")
        user_id = int(parameters[0])
        if not 0 < user_id < 2**63:
            raise ValueError("Invalid user ID")
        self._user_id = user_id
        self._users = users
        self._orders = orders

    def run(self) -> str:
        user = self._users.get_user_by_id(self._user_id)
        if user is None:
            raise PermissionError("User not found")
        cart = user.cart
        if cart is None:
            raise ValueError("Cart is empty")
        order = cart.create_order(self._orders)
        return f"Заказ оформлен на сумму {order.get_price()}."
