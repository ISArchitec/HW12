import unittest
from decimal import Decimal

from order import Offer, OrderItem


class OrderItemTest(unittest.TestCase):
    def test_price_multiplies_decimal_without_rounding(self):
        item = OrderItem(Offer(17, None, Decimal("2.50"), True), 3)
        self.assertEqual(item.get_price(), Decimal("7.50"))

    def test_zero_price_stays_zero_for_multiple_books(self):
        item = OrderItem(Offer(17, None, Decimal("0.00"), True), 5)
        self.assertEqual(item.get_price(), Decimal("0.00"))

    def test_quantity_must_be_positive(self):
        for quantity in (0, -1):
            with self.subTest(quantity=quantity), self.assertRaises(ValueError):
                OrderItem(Offer(17, None, Decimal("2.50"), True), quantity)

    def test_offer_and_quantity_are_read_only(self):
        item = OrderItem(Offer(17, None, Decimal("2.50"), True), 2)
        with self.assertRaises(AttributeError):
            item.offer = Offer(18, None, Decimal("3.00"), True)
        with self.assertRaises(AttributeError):
            item.quantity = 3

    def test_price_requires_finite_nonnegative_offer_price(self):
        for price in (None, Decimal("NaN"), Decimal("Infinity"), Decimal("-0.01")):
            with self.subTest(price=price):
                item = OrderItem(Offer(17, None, price, False), 2)
                with self.assertRaises(ValueError):
                    item.get_price()
