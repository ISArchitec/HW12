import unittest
from decimal import Decimal
from unittest.mock import Mock

from application.pay_order_scenario import PayOrderScenario
from order import IOrderStorage, Order, OrderStatus
from payment import IPaymentStorage, PaymentFactory


class PayOrderScenarioTest(unittest.TestCase):
    def setUp(self):
        self.orders = Mock(spec=IOrderStorage)
        self.payments = Mock(spec=IPaymentStorage)
        self.order = Order(11, 42, [], status=OrderStatus.NEW, storage=self.orders)
        self.order._items = []

    def scenario(self, *parameters: str) -> PayOrderScenario:
        return PayOrderScenario(self.orders, self.payments, list(parameters))

    def test_requires_exactly_three_parameters(self):
        for parameters in ((), ["42"], ["42", "7"], ["42", "7", "x", "extra"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_values(self):
        for index in range(2):
            for value in ("", "-1", "0", "abc", str(2**63)):
                parameters = ["42", "7", "credit_card"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_unknown_payment_method_fails(self):
        self.orders.get_order.return_value = self.order
        with self.assertRaises(ValueError):
            self.scenario("42", "11", "unknown").run()

    def test_unknown_order_raises(self):
        self.orders.get_order.return_value = None
        with self.assertRaises(KeyError):
            self.scenario("42", "11", "credit_card").run()

    def test_pays_new_order(self):
        self.order._items = []
        self.order.get_price = lambda: Decimal("12.50")
        self.orders.get_order.return_value = self.order
        self.scenario("42", "11", "credit_card").run()
        self.payments.save.assert_called_once()
        saved = self.payments.save.call_args.args[0]
        self.assertEqual(saved.order_id, 11)
        self.assertEqual(saved.method, "credit_card")
        self.assertEqual(saved.status, "paid")
