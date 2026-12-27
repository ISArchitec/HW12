import unittest
from decimal import Decimal

from order import Offer


class OfferTest(unittest.TestCase):
    def test_amount_defaults_to_zero_and_can_be_changed(self):
        offer = Offer(17, None, Decimal("799.90"), True)
        self.assertEqual(offer.get_amount(), 0)
        offer.set_amount(5)
        self.assertEqual(offer.get_amount(), 5)

    def test_actual_offer_requires_nonnegative_finite_price(self):
        for price in (None, Decimal("-0.01"), Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")):
            with self.subTest(price=price), self.assertRaises(ValueError):
                Offer(17, None, price, True)

    def test_zero_is_a_valid_price(self):
        offer = Offer(17, None, Decimal("0.00"), True)
        self.assertEqual(offer.price, Decimal("0.00"))
