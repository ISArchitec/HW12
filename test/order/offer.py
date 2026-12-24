import unittest
from decimal import Decimal

from order import Offer


class OfferTest(unittest.TestCase):
    def test_amount_defaults_to_zero_and_can_be_changed(self):
        offer = Offer(17, None, Decimal("799.90"), True)
        self.assertEqual(offer.get_amount(), 0)
        offer.set_amount(5)
        self.assertEqual(offer.get_amount(), 5)
