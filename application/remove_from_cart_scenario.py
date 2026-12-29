from account import IUserStorage
from application.i_scenario import IScenario
from order import Cart, ICartStorage


class RemoveFromCartScenario(IScenario):
    def __init__(
        self, users: IUserStorage, carts: ICartStorage, parameters: list[str],
    ):
        if len(parameters) != 2 or any(
            len(value) > 19 or not value.isdecimal() for value in parameters
        ):
            raise ValueError("Expected user ID and offer ID")
        user_id, offer_id = map(int, parameters)
        if not all(0 < value < 2**63 for value in (user_id, offer_id)):
            raise ValueError("Invalid user ID or offer ID")
        self._user_id = user_id
        self._offer_id = offer_id
        self._users = users
        self._carts = carts

    def run(self) -> str:
        user = self._users.get_user_by_id(self._user_id)
        if user is None:
            raise PermissionError("User not found")
        cart = user.cart
        if cart is None:
            raise ValueError("Cart is empty")
        cart.remove_offer(self._offer_id)
        return "Книга удалена из корзины."
