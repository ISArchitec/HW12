import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import database
from book.book_description import BookDescription
from book.i_book_storage import IBookStorage
from book.sqlite_wish_list_storage import SQLiteWishListStorage
from book.wish_list import WishList
from database import wish_lists
from database.wish_list_record import WishListRecord


class SQLiteWishListStorageTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, HW12_SEED_DEMO_DATA="1", DB_PATH=str(Path(directory.name) / "wish_lists.sqlite3"))
        environment.start()
        self.addCleanup(environment.stop)
        self.book_storage = Mock(spec=IBookStorage)
        self.storage = SQLiteWishListStorage(self.book_storage)
        self.user_id = database.insert_user(database.UserCredentials("Лея", "hash")).id

    def test_get_returns_ordered_book_references_without_loading_books(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (3, 1)))
        result = self.storage.get_wish_list(self.user_id, "Позже")
        self.assertEqual([book.id for book in result.get_books()], [3, 1])
        self.book_storage.get_book_description.assert_not_called()

    def test_accessing_book_field_uses_injected_book_storage(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (1,)))
        self.book_storage.get_book_description.return_value = BookDescription(1, 0, title="Война и мир")
        book, = self.storage.get_wish_list(self.user_id, "Позже").get_books()
        self.assertEqual(book.title, "Война и мир")
        self.book_storage.get_book_description.assert_called_once_with(1)

    def test_find_returns_list_references_without_loading_their_books(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (1,)))
        with patch.object(wish_lists, "get_wish_list", wraps=wish_lists.get_wish_list) as load:
            result = self.storage.find(self.user_id, "Поз")
            self.assertEqual([(item.user_id, item.name) for item in result], [(self.user_id, "Позже")])
            load.assert_not_called()

    def test_get_books_loads_a_list_returned_by_find_on_demand(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (2, 1)))
        result, = self.storage.find(self.user_id, "Позже")
        with patch.object(wish_lists, "get_wish_list", wraps=wish_lists.get_wish_list) as load:
            self.assertEqual([book.id for book in result.get_books()], [2, 1])
            load.assert_called_once_with(self.user_id, "Позже")

    def test_save_creates_list_with_ordered_books(self):
        wish_list = WishList("Позже", self.user_id, storage=self.storage, books=(
            BookDescription(2, 0), BookDescription(1, 0),
        ))
        self.storage.save(wish_list)
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Позже"),
                         WishListRecord(self.user_id, "Позже", (2, 1)))

    def test_save_passes_database_record_instead_of_domain_object(self):
        wish_list = WishList("Позже", self.user_id, storage=self.storage, books=(BookDescription(1, 0),))
        with patch.object(wish_lists, "save") as save_record:
            self.storage.save(wish_list)
        save_record.assert_called_once_with(WishListRecord(self.user_id, "Позже", (1,)))

    def test_save_replaces_books_after_public_list_edits(self):
        wish_list = WishList("Позже", self.user_id, storage=self.storage, books=(BookDescription(1, 0),))
        self.storage.save(wish_list)
        wish_list.remove_book_description(BookDescription(1, 0))
        wish_list.add_book_description(BookDescription(2, 0))
        self.storage.save(wish_list)
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Позже").book_description_ids, (2,))

    def test_save_empty_list_removes_previously_saved_book_links(self):
        wish_lists.save(WishListRecord(self.user_id, "Позже", (1,)))
        wish_list = self.storage.get_wish_list(self.user_id, "Позже")
        wish_list.remove_book_description(BookDescription(1, 0))
        self.storage.save(wish_list)
        self.assertEqual(wish_lists.get_wish_list(self.user_id, "Позже").book_description_ids, ())

    def test_remove_deletes_saved_list(self):
        wish_list = WishList("Позже", self.user_id, storage=self.storage)
        self.storage.save(wish_list)
        wish_list.remove()
        with self.assertRaises(KeyError):
            self.storage.get_wish_list(self.user_id, "Позже")

    def test_delete_missing_list_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.storage.delete(WishList("Нет", self.user_id, storage=self.storage))
