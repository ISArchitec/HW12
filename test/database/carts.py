import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from database import carts, offers
from database.cart_item_record import CartItemRecord
from database.cart_record import CartRecord
from database.offer_record import OfferRecord


class CartsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, HW12_SEED_DEMO_DATA="1", DB_PATH=str(Path(directory.name) / "carts.sqlite3"))
        environment.start()
        self.addCleanup(environment.stop)
        carts.initialize()
        self.user_id = database.insert_user(database.UserCredentials("Лея", "hash")).id

    def test_missing_cart_does_not_exist(self):
        self.assertFalse(carts.exists(self.user_id))

    def test_missing_cart_returns_none(self):
        self.assertIsNone(carts.get_cart(self.user_id))

    def test_saved_empty_cart_exists(self):
        carts.save(CartRecord(self.user_id, ()))
        self.assertTrue(carts.exists(self.user_id))

    def test_empty_cart_round_trips(self):
        record = CartRecord(self.user_id, ())
        carts.save(record)
        self.assertEqual(carts.get_cart(self.user_id), record)

    def test_items_keep_saved_order_and_quantities(self):
        record = CartRecord(self.user_id, (CartItemRecord(2, 3), CartItemRecord(1, 1)))
        carts.save(record)
        self.assertEqual(carts.get_cart(self.user_id), record)

    def test_saving_existing_cart_replaces_items_and_order(self):
        carts.save(CartRecord(self.user_id, (CartItemRecord(1, 1), CartItemRecord(2, 2))))
        replacement = CartRecord(self.user_id, (CartItemRecord(2, 4), CartItemRecord(1, 3)))
        carts.save(replacement)
        self.assertEqual(carts.get_cart(self.user_id), replacement)

    def test_replacing_items_with_empty_cart_preserves_cart(self):
        carts.save(CartRecord(self.user_id, (CartItemRecord(1, 2),)))
        carts.save(CartRecord(self.user_id, ()))
        self.assertEqual(carts.get_cart(self.user_id), CartRecord(self.user_id, ()))

    def test_carts_of_different_users_are_independent(self):
        other_id = database.insert_user(database.UserCredentials("Хан", "hash")).id
        first = CartRecord(self.user_id, (CartItemRecord(1, 2),))
        second = CartRecord(other_id, (CartItemRecord(2, 5),))
        carts.save(first)
        carts.save(second)
        self.assertEqual((carts.get_cart(self.user_id), carts.get_cart(other_id)), (first, second))

    def test_duplicate_offer_is_rejected_without_creating_cart(self):
        with self.assertRaises(ValueError):
            carts.save(CartRecord(self.user_id, (CartItemRecord(1, 1), CartItemRecord(1, 2))))
        self.assertFalse(carts.exists(self.user_id))

    def test_invalid_owner_ids_are_rejected_without_creating_cart(self):
        for owner_id in (0, -1, 2**63):
            with self.subTest(owner_id=owner_id):
                with self.assertRaises(ValueError):
                    carts.save(CartRecord(owner_id, ()))
                self.assertFalse(carts.exists(self.user_id))

    def test_invalid_offer_ids_are_rejected_without_creating_cart(self):
        for offer_id in (0, -1, 2**63):
            with self.subTest(offer_id=offer_id):
                with self.assertRaises(ValueError):
                    carts.save(CartRecord(self.user_id, (CartItemRecord(offer_id, 1),)))
                self.assertFalse(carts.exists(self.user_id))

    def test_invalid_quantities_are_rejected_without_creating_cart(self):
        for quantity in (0, -1, 2**63):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValueError):
                    carts.save(CartRecord(self.user_id, (CartItemRecord(1, quantity),)))
                self.assertFalse(carts.exists(self.user_id))

    def test_missing_owner_is_rejected_without_creating_cart(self):
        with self.assertRaises(KeyError):
            carts.save(CartRecord(999999, ()))
        self.assertFalse(carts.exists(999999))

    def test_missing_offer_is_rejected_without_creating_cart(self):
        with self.assertRaises(KeyError):
            carts.save(CartRecord(self.user_id, (CartItemRecord(999999, 1),)))
        self.assertFalse(carts.exists(self.user_id))

    def test_missing_offer_keeps_previous_items(self):
        original = CartRecord(self.user_id, (CartItemRecord(1, 2),))
        carts.save(original)
        with self.assertRaises(KeyError):
            carts.save(CartRecord(self.user_id, (CartItemRecord(2, 1), CartItemRecord(999999, 1))))
        self.assertEqual(carts.get_cart(self.user_id), original)

    def test_external_transaction_rolls_back_cart_creation(self):
        with self.assertRaisesRegex(RuntimeError, "cancel"):
            with database.transaction(write=True):
                carts.save(CartRecord(self.user_id, (CartItemRecord(1, 2),)))
                raise RuntimeError("cancel")
        self.assertFalse(carts.exists(self.user_id))

    def test_more_than_900_offers_crosses_validation_batch_boundary(self):
        offer_ids = tuple(range(1000, 1901))
        with database.transaction(write=True) as commit:
            for offer_id in offer_ids:
                offers.save(OfferRecord(offer_id, None, "1.00", True, 1))
            commit()
        record = CartRecord(self.user_id, tuple(CartItemRecord(offer_id, 1) for offer_id in offer_ids))
        carts.save(record)
        self.assertEqual(carts.get_cart(self.user_id), record)

    def test_repeated_initialize_preserves_saved_cart(self):
        record = CartRecord(self.user_id, (CartItemRecord(1, 2),))
        carts.save(record)
        carts.initialize()
        self.assertEqual(carts.get_cart(self.user_id), record)
