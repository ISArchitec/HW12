import unittest
from unittest.mock import Mock

from application.return_books_scenario import ReturnBooksScenario
from order import IOrderStorage, IReturnStorage, Order, OrderStatus


class ReturnBooksScenarioTest(unittest.TestCase):
    def setUp(self):
        self.orders = Mock(spec=IOrderStorage)
        self.returns = Mock(spec=IReturnStorage)
        self.order = Order(11, 42, [], status=OrderStatus.NEW, storage=self.orders)
        self.order.get_price = lambda: __import__("decimal", fromlist=["Decimal"]).Decimal("12.50")

    def scenario(self, *parameters: str) -> ReturnBooksScenario:
        return ReturnBooksScenario(self.orders, self.returns, list(parameters))

    def test_requires_at_least_three_parameters(self):
        for parameters in ((), ["42"], ["42", "11"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_ids(self):
        for index in range(2):
            for value in ("", "-1", "0", "abc", str(2**63)):
                parameters = ["42", "11", "INV-1"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_rejects_blank_inventory_number(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "11", " ").run()

    def test_unknown_order_raises(self):
        self.orders.get_order.return_value = None
        with self.assertRaises(KeyError):
            self.scenario("42", "11", "INV-1").run()

    def test_creates_return(self):
        self.orders.get_order.return_value = self.order
        self.returns.save.return_value = None
        result = self.scenario("42", "11", "INV-1").run()
        self.returns.save.assert_called_once()
        ret = self.returns.save.call_args.args[0]
        self.assertEqual(ret.order_id, 11)
        self.assertIn("12.50", result)
