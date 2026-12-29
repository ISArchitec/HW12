import unittest
from unittest.mock import Mock

from application.cancel_order_scenario import CancelOrderScenario
from order import IOrderStorage, Order, OrderItem, OrderStatus
from order.offer import Offer


class CancelOrderScenarioTest(unittest.TestCase):
    def setUp(self):
        self.orders = Mock(spec=IOrderStorage)
        self.order = Order(11, 42, [OrderItem(Offer(7, None, None, None, 5), 2)], status=OrderStatus.NEW, storage=self.orders)

    def scenario(self, *parameters: str) -> CancelOrderScenario:
        return CancelOrderScenario(self.orders, list(parameters))

    def test_requires_exactly_two_parameters(self):
        for parameters in ((), ["42"], ["42", "7", "extra"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_values(self):
        for index in range(2):
            for value in ("", "-1", "0", "abc", str(2**63)):
                parameters = ["42", "7"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_unknown_order_raises(self):
        self.orders.get_order.return_value = None
        with self.assertRaises(KeyError):
            self.scenario("42", "11").run()

    def test_foreign_order_raises(self):
        self.orders.get_order.return_value = Order(11, 99, [], storage=self.orders)
        with self.assertRaises(KeyError):
            self.scenario("42", "11").run()

    def test_cancels_new_order(self):
        self.orders.get_order.return_value = self.order
        self.scenario("42", "11").run()
        self.assertEqual(self.order.status, OrderStatus.CANCELLED)
        self.orders.save.assert_called_once_with(self.order)

    def test_cannot_cancel_sent_order(self):
        sent = Order(11, 42, [], status=OrderStatus.SENT, storage=self.orders)
        self.orders.get_order.return_value = sent
        with self.assertRaises(ValueError):
            self.scenario("42", "11").run()
