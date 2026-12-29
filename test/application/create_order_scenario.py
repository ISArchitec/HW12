import unittest
from decimal import Decimal
from unittest.mock import Mock

from account import IUserStorage, User
from application.create_order_scenario import CreateOrderScenario
from order import Cart, IOrderStorage, Offer, OrderItem


class CreateOrderScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.orders = Mock(spec=IOrderStorage)
        self.cart = Cart(42, storage=self.orders)
        self.users.get_user_by_id.return_value = User("Лея", 42)

    def scenario(self, *parameters: str) -> CreateOrderScenario:
        return CreateOrderScenario(self.users, self.orders, list(parameters))

    def test_requires_exactly_one_parameter(self):
        for parameters in ((), ["42", "7"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_values(self):
        for value in ("", "-1", "0", "abc", str(2**63)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.scenario(value)

    def test_missing_user_denies_access(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            self.scenario("42").run()

    def test_empty_cart_fails(self):
        self.users.get_user_by_id.return_value = User("Лея", 42)
        with self.assertRaises(ValueError):
            self.scenario("42").run()

    def test_creates_order(self):
        offer = Offer(7, None, Decimal("12.50"), True, 5)
        self.cart._items = [OrderItem(offer, 2)]
        self.users.get_user_by_id.return_value = User("Лея", 42, cart=self.cart)
        self.scenario("42").run()
        self.orders.save.assert_called_once()
        saved = self.orders.save.call_args.args[0]
        self.assertEqual(saved.user_id, 42)
        self.assertEqual(saved.status, "new")
