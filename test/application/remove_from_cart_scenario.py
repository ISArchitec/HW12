import unittest
from unittest.mock import Mock

from account import IUserStorage, User
from application.remove_from_cart_scenario import RemoveFromCartScenario
from order import Cart, ICartStorage, Offer, OrderItem


class RemoveFromCartScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.carts = Mock(spec=ICartStorage)
        self.cart = Cart(42, storage=self.carts)
        self.users.get_user_by_id.return_value = User("Лея", 42)

    def scenario(self, *parameters: str) -> RemoveFromCartScenario:
        return RemoveFromCartScenario(self.users, self.carts, list(parameters))

    def test_requires_exactly_two_parameters(self):
        for parameters in ((), ["42"], ["42", "7", "extra"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_values(self):
        for index in range(2):
            for value in ("", "-1", "0", "abc", str(2**63), "9" * 4301):
                parameters = ["42", "7"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_missing_user_denies_access(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            self.scenario("42", "7").run()

    def test_removes_offer_from_cart(self):
        offer = Offer(7, None, None, None, 5)
        self.cart._items = [OrderItem(offer, 2)]
        self.users.get_user_by_id.return_value = User("Лея", 42, cart=self.cart)
        self.scenario("42", "7").run()
        self.carts.save.assert_called_once_with(self.cart)
        self.assertEqual(list(self.cart.get_items()), [])

    def test_unknown_offer_raises(self):
        self.users.get_user_by_id.return_value = User("Лея", 42, cart=self.cart)
        with self.assertRaises(KeyError):
            self.scenario("42", "99").run()
