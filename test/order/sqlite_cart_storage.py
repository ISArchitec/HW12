import os
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

import database
from book import BookDescription, IBookStorage
from database import carts
from database.cart_item_record import CartItemRecord
from database.cart_record import CartRecord
from order import Cart, OrderItem, Offer
from order.i_offer_storage import IOfferStorage
from order.sqlite_cart_storage import SQLiteCartStorage


class SQLiteCartStorageTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, HW12_SEED_DEMO_DATA="1", DB_PATH=str(Path(directory.name) / "sqlite_cart_storage.sqlite3"))
        environment.start()
        self.addCleanup(environment.stop)
        self.offers = Mock(spec=IOfferStorage)
        self.storage = SQLiteCartStorage(self.offers)
        self.user_id = database.insert_user(database.UserCredentials("Лея", "hash")).id
        self.first = Offer(1, BookDescription(1, 0), Decimal("12.50"), True, 5)
        self.second = Offer(2, BookDescription(2, 0), Decimal("7.00"), True, 6)
        self.offers.get_offer.side_effect = {1: self.first, 2: self.second}.__getitem__

    def test_missing_cart_returns_none_without_loading_offers(self):
        self.assertIsNone(self.storage.get_cart(self.user_id))
        self.offers.get_offer.assert_not_called()

    def test_get_empty_cart_returns_loaded_empty_items(self):
        carts.save(CartRecord(self.user_id, ()))
        cart = self.storage.get_cart(self.user_id)
        self.assertEqual((cart.user_id, tuple(cart.get_items())), (self.user_id, ()))
        self.offers.get_offer.assert_not_called()

    def test_get_cart_restores_order_and_quantities_through_offer_storage(self):
        carts.save(CartRecord(self.user_id, (CartItemRecord(2, 3), CartItemRecord(1, 1))))
        cart = self.storage.get_cart(self.user_id)
        self.assertEqual([(item.offer.id, item.quantity) for item in cart.get_items()], [(2, 3), (1, 1)])
        self.assertEqual(self.offers.get_offer.call_args_list, [unittest.mock.call(2), unittest.mock.call(1)])

    def test_get_cart_keeps_book_description_lazy(self):
        books = Mock(spec=IBookStorage)
        self.offers.get_offer.side_effect = None
        self.offers.get_offer.return_value = Offer(1, BookDescription(1, storage=books), Decimal("12.50"), True, 5)
        carts.save(CartRecord(self.user_id, (CartItemRecord(1, 1),)))
        cart = self.storage.get_cart(self.user_id)
        self.assertEqual(next(iter(cart.get_items())).offer.book_description.id, 1)
        books.get_book_description.assert_not_called()

    def test_save_converts_cart_to_database_only_record(self):
        cart = Cart(self.user_id, storage=self.storage, items=(OrderItem(self.second, 2), OrderItem(self.first, 4)))
        with patch.object(carts, "save") as save_record:
            self.storage.save(cart)
        save_record.assert_called_once_with(CartRecord(self.user_id, (CartItemRecord(2, 2), CartItemRecord(1, 4))))

    def test_save_and_get_round_trip_empty_and_ordered_carts(self):
        self.storage.save(Cart(self.user_id, storage=self.storage, items=()))
        self.assertEqual(tuple(self.storage.get_cart(self.user_id).get_items()), ())
        self.storage.save(Cart(self.user_id, storage=self.storage, items=(OrderItem(self.second, 2), OrderItem(self.first, 1))))
        self.assertEqual(
            [(item.offer.id, item.quantity) for item in self.storage.get_cart(self.user_id).get_items()],
            [(2, 2), (1, 1)],
        )

    def test_save_lazy_cart_loads_items_before_writing(self):
        record = CartRecord(self.user_id, (CartItemRecord(1, 2),))
        carts.save(record)
        lazy = Cart(self.user_id, storage=self.storage, items=None)
        self.storage.save(lazy)
        self.assertEqual(carts.get_cart(self.user_id), record)
        self.offers.get_offer.assert_called_once_with(1)

    def test_get_cart_propagates_missing_offer(self):
        carts.save(CartRecord(self.user_id, (CartItemRecord(1, 1),)))
        self.offers.get_offer.side_effect = KeyError(1)
        with self.assertRaises(KeyError):
            self.storage.get_cart(self.user_id)
        self.offers.get_offer.assert_called_once_with(1)

    def test_get_cart_rejects_invalid_quantity_from_database_record(self):
        with patch.object(carts, "get_cart", return_value=CartRecord(self.user_id, (CartItemRecord(1, 0),))):
            with self.assertRaises(ValueError):
                self.storage.get_cart(self.user_id)
