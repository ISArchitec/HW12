import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from database import books, wish_lists
from database.book_record import BookRecord
from database.wish_list_record import WishListRecord


class WishListsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, HW12_SEED_DEMO_DATA="1", DB_PATH=str(Path(directory.name) / "wish_lists.sqlite3"))
        environment.start()
        self.addCleanup(environment.stop)
        wish_lists.initialize()
        self.user_id = database.insert_user(database.UserCredentials("Лея", "hash")).id

    def test_empty_list_round_trips_as_loaded_empty_books(self):
        record = WishListRecord(self.user_id, "Позже", ())
        wish_lists.save(record)
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Позже"), record)

    def test_books_keep_their_saved_order(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (3, 1, 2)))
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Позже").book_description_ids, (3, 1, 2))

    def test_saving_existing_list_replaces_books_and_order(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (1, 2)))
        wish_lists.save(WishListRecord(self.user_id, "Позже", (3, 1)))
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Позже").book_description_ids, (3, 1))

    def test_same_name_belongs_to_separate_users(self):
        other_id = database.insert_user(database.UserCredentials("Хан", "hash")).id
        wish_lists.save(WishListRecord(self.user_id, "Позже", (1,)))
        wish_lists.save(WishListRecord(other_id, "Позже", (2,)))
        self.assertEqual(
            (wish_lists.get_wish_list(self.user_id, "Позже").book_description_ids,
             wish_lists.get_wish_list(other_id, "Позже").book_description_ids),
            ((1,), (2,)),
        )

    def test_find_matches_unicode_casefolded_name_and_returns_lazy_record(self):
        wish_lists.save(WishListRecord(self.user_id, "Фантастика", (1,)))
        self.assertEqual(wish_lists.find(self.user_id, "ФАНТА"), [WishListRecord(self.user_id, "Фантастика")])

    def test_find_empty_query_returns_all_names_in_creation_order_without_books(self):
        wish_lists.save(WishListRecord(self.user_id, "Второй", (2,)))
        wish_lists.save(WishListRecord(self.user_id, "Первый", (1,)))
        self.assertEqual(
            wish_lists.find(self.user_id, ""),
            [WishListRecord(self.user_id, "Второй"), WishListRecord(self.user_id, "Первый")],
        )

    def test_find_never_returns_another_users_lists(self):
        other_id = database.insert_user(database.UserCredentials("Хан", "hash")).id
        wish_lists.save(WishListRecord(other_id, "Позже", (1,)))
        self.assertEqual(wish_lists.find(self.user_id, ""), [])

    def test_get_missing_list_raises_key_error(self):
        with self.assertRaises(KeyError):
            wish_lists.get_wish_list(self.user_id, "Нет")

    def test_delete_removes_list_from_search(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (1, 2)))
        wish_lists.delete(self.user_id, "Позже")
        self.assertEqual(wish_lists.find(self.user_id, ""), [])

    def test_delete_missing_list_raises_key_error(self):
        with self.assertRaises(KeyError):
            wish_lists.delete(self.user_id, "Нет")

    def test_save_rejects_blank_name_without_creating_a_list(self):
        with self.assertRaises(ValueError):
            wish_lists.save(WishListRecord(self.user_id, " \t ", ()))
        self.assertEqual(wish_lists.find(self.user_id, ""), [])

    def test_save_rejects_lazy_record_without_creating_a_list(self):
        with self.assertRaises(ValueError):
            wish_lists.save(WishListRecord(self.user_id, "Позже"))
        self.assertEqual(wish_lists.find(self.user_id, ""), [])

    def test_save_rejects_duplicate_book_ids_without_creating_a_list(self):
        with self.assertRaises(ValueError):
            wish_lists.save(WishListRecord(self.user_id, "Позже", (1, 1)))
        self.assertEqual(wish_lists.find(self.user_id, ""), [])

    def test_save_rejects_missing_owner_without_creating_a_list(self):
        with self.assertRaises(KeyError):
            wish_lists.save(WishListRecord(999999, "Позже", (1,)))
        self.assertEqual(wish_lists.find(999999, ""), [])

    def test_save_rejects_missing_book_and_keeps_previous_books(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (1, 2)))
        with self.assertRaises(KeyError):
            wish_lists.save(WishListRecord(self.user_id, "Позже", (3, 999999)))
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Позже").book_description_ids, (1, 2))

    def test_external_transaction_rolls_back_list_creation(self):
        with self.assertRaisesRegex(RuntimeError, "cancel"):
            with database.transaction(write=True):
                wish_lists.save(WishListRecord(self.user_id, "Позже", (1,)))
                raise RuntimeError("cancel")
        self.assertEqual(wish_lists.find(self.user_id, ""), [])

    def test_more_than_900_books_crosses_validation_batch_boundary(self):
        book_ids = tuple(range(1000, 1901))
        with database.transaction(write=True) as commit:
            for book_id in book_ids:
                books.save(BookRecord(book_id, 0, str(book_id)))
            commit()
        wish_lists.save(WishListRecord(self.user_id, "Большой", book_ids))
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Большой").book_description_ids, book_ids)

    def test_repeated_initialize_preserves_saved_list(self):
        record = WishListRecord(self.user_id, "Позже", (1,))
        wish_lists.save(record)
        wish_lists.initialize()
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Позже"), record)
