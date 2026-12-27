import unittest
from decimal import Decimal
from unittest.mock import Mock

from book.book_description import BookDescription
from order import Cart, ICartStorage, Offer, OrderItem


class CartTest(unittest.TestCase):
    def setUp(self):
        self.storage = Mock(spec=ICartStorage)
        self.book = BookDescription(7, 0, "Книга")

    def offer(self, id=17, price="2.50", actual=True, amount=5, book=True):
        return Offer(id, self.book if book else None, Decimal(price), actual, amount)

    def test_user_id_must_be_positive(self):
        for user_id in (0, -1):
            with self.subTest(user_id=user_id), self.assertRaises(ValueError):
                Cart(user_id, storage=self.storage)

    def test_user_id_is_read_only(self):
        cart = Cart(42, storage=self.storage)
        self.assertEqual(cart.user_id, 42)
        with self.assertRaises(AttributeError):
            cart.user_id = 43

    def test_loaded_empty_cart_has_zero_price_without_storage_read(self):
        cart = Cart(42, storage=self.storage)
        self.assertEqual((cart.get_items(), cart.get_price()), ((), Decimal("0")))
        self.storage.get_cart.assert_not_called()

    def test_constructor_rejects_duplicate_offer_ids(self):
        first = OrderItem(self.offer(), 1)
        duplicate = OrderItem(self.offer(), 2)
        with self.assertRaises(ValueError):
            Cart(42, storage=self.storage, items=(first, duplicate))

    def test_lazy_cart_loads_once_and_preserves_item_order(self):
        self.storage.get_cart.return_value = Cart(42, storage=self.storage, items=(
            OrderItem(self.offer(17), 2), OrderItem(self.offer(18), 1),
        ))
        cart = Cart(42, storage=self.storage, items=None)
        self.assertEqual([item.offer.id for item in (*cart.get_items(), *cart.get_items())], [17, 18, 17, 18])
        self.storage.get_cart.assert_called_once_with(42)

    def test_lazy_cart_rejects_missing_storage_record(self):
        self.storage.get_cart.return_value = None
        with self.assertRaises(KeyError):
            Cart(42, storage=self.storage, items=None).get_items()

    def test_lazy_cart_rejects_foreign_user_record(self):
        self.storage.get_cart.return_value = Cart(43, storage=self.storage)
        with self.assertRaises(ValueError):
            Cart(42, storage=self.storage, items=None).get_items()

    def test_lazy_cart_rejects_another_lazy_reference(self):
        self.storage.get_cart.return_value = Cart(42, storage=self.storage, items=None)
        with self.assertRaises(ValueError):
            Cart(42, storage=self.storage, items=None).get_items()

    def test_lazy_cart_propagates_storage_failure(self):
        self.storage.get_cart.side_effect = OSError("offline")
        with self.assertRaises(OSError):
            Cart(42, storage=self.storage, items=None).get_items()

    def test_add_offer_creates_item_and_calculates_total(self):
        cart = Cart(42, storage=self.storage)
        cart.add_offer(self.offer(), 2)
        self.assertEqual([(item.offer.id, item.quantity) for item in cart.get_items()], [(17, 2)])
        self.assertEqual(cart.get_price(), Decimal("5.00"))

    def test_multiple_offers_add_their_decimal_prices(self):
        cart = Cart(42, storage=self.storage)
        cart.add_offer(self.offer(17, "2.50"), 2)
        cart.add_offer(self.offer(18, "1.25"), 3)
        self.assertEqual(cart.get_price(), Decimal("8.75"))

    def test_add_offer_accepts_exact_available_amount(self):
        cart = Cart(42, storage=self.storage)
        cart.add_offer(self.offer(amount=5), 5)
        self.assertEqual(cart.get_items()[0].quantity, 5)

    def test_add_offer_rejects_zero_stock_without_changing_cart(self):
        cart = Cart(42, storage=self.storage)
        with self.assertRaises(ValueError):
            cart.add_offer(self.offer(amount=0), 1)
        self.assertEqual(cart.get_items(), ())

    def test_repeated_offer_uses_current_offer_and_preserves_order(self):
        first = self.offer(17, "2.50")
        second = self.offer(18, "1.00")
        updated = self.offer(17, "3.00")
        cart = Cart(42, storage=self.storage, items=(OrderItem(first, 1), OrderItem(second, 1)))
        cart.add_offer(updated, 2)
        self.assertEqual([(item.offer.id, item.quantity) for item in cart.get_items()], [(17, 3), (18, 1)])
        self.assertIs(cart.get_items()[0].offer, updated)

    def test_add_to_lazy_cart_preserves_loaded_item_and_loads_once(self):
        self.storage.get_cart.return_value = Cart(42, storage=self.storage, items=(OrderItem(self.offer(17), 1),))
        cart = Cart(42, storage=self.storage, items=None)
        cart.add_offer(self.offer(18), 1)
        self.assertEqual([item.offer.id for item in cart.get_items()], [17, 18])
        self.storage.get_cart.assert_called_once_with(42)

    def test_add_offer_rejects_nonpositive_quantity(self):
        for quantity in (0, -1):
            with self.subTest(quantity=quantity), self.assertRaises(ValueError):
                Cart(42, storage=self.storage).add_offer(self.offer(), quantity)

    def test_add_offer_rejects_inactive_offer(self):
        for actual in (False, None):
            with self.subTest(actual=actual), self.assertRaises(ValueError):
                Cart(42, storage=self.storage).add_offer(self.offer(actual=actual), 1)

    def test_add_offer_rejects_offer_without_book(self):
        with self.assertRaises(ValueError):
            Cart(42, storage=self.storage).add_offer(self.offer(book=False), 1)

    def test_add_offer_rejects_invalid_price_from_offer(self):
        offer = Mock(spec=Offer, id=17, is_actual=True, book_description=self.book, price=Decimal("NaN"))
        offer.get_amount.return_value = 5
        with self.assertRaises(ValueError):
            Cart(42, storage=self.storage).add_offer(offer, 1)

    def test_rejected_extra_quantity_does_not_change_item(self):
        cart = Cart(42, storage=self.storage, items=(OrderItem(self.offer(amount=2), 2),))
        with self.assertRaises(ValueError):
            cart.add_offer(self.offer(amount=2), 1)
        self.assertEqual(cart.get_items()[0].quantity, 2)

    def test_items_snapshot_does_not_change_after_replacing_item(self):
        cart = Cart(42, storage=self.storage, items=(OrderItem(self.offer(), 1),))
        before = cart.get_items()
        cart.add_offer(self.offer(), 1)
        self.assertEqual(before[0].quantity, 1)
        self.assertEqual(cart.get_items()[0].quantity, 2)

    def test_add_offer_does_not_persist_before_scenario_saves(self):
        cart = Cart(42, storage=self.storage)
        cart.add_offer(self.offer(), 1)
        self.storage.save.assert_not_called()
        self.storage.get_cart.assert_not_called()
