import unittest
from unittest.mock import Mock

from application.check_order_scenario import CheckOrderScenario
from order import IDeliveryStorage, IOrderStorage, Delivery, Order


class CheckOrderScenarioTest(unittest.TestCase):
    def setUp(self):
        self.orders = Mock(spec=IOrderStorage)
        self.deliveries = Mock(spec=IDeliveryStorage)
        self.order = Order(11, 42, [], storage=self.orders)
        self.delivery = Delivery(3, 11, "new", storage=self.deliveries)
        self.orders.get_order.return_value = self.order
        self.deliveries.get_new_deliveries_for_order.return_value = [self.delivery]

    def scenario(self, *parameters: str) -> CheckOrderScenario:
        return CheckOrderScenario(self.orders, self.deliveries, list(parameters))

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
            self.scenario("42", "7").run()

    def test_no_new_deliveries_fails(self):
        self.deliveries.get_new_deliveries_for_order.return_value = []
        with self.assertRaises(ValueError):
            self.scenario("42", "7").run()

    def test_checks_all_new_deliveries(self):
        self.scenario("42", "7").run()
        self.assertEqual(self.delivery.status, "checked")
        self.deliveries.save.assert_called_once_with(self.delivery)
