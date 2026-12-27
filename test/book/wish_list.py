import unittest
from unittest.mock import Mock

from book.book_description import BookDescription
from book.i_wish_list_storage import IWishListStorage
from book.wish_list import WishList


class WishListTest(unittest.TestCase):
    def setUp(self):
        self.storage = Mock(spec=IWishListStorage)
        self.first = BookDescription(7, 0)
        self.second = BookDescription(8, 0)

    def test_rejects_blank_name(self):
        for name in ("", " ", "\u2003"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                WishList(name, 1, storage=self.storage)

    def test_requires_storage_argument(self):
        with self.assertRaises(TypeError):
            WishList("Читаю", 1)

    def test_rejects_none_storage(self):
        with self.assertRaises(ValueError):
            WishList("Читаю", 1, storage=None)

    def test_name_is_read_only(self):
        wish_list = WishList("Читаю", 1, storage=self.storage)
        self.assertEqual(wish_list.name, "Читаю")
        with self.assertRaises(AttributeError):
            wish_list.name = "Другое"

    def test_user_id_is_read_only(self):
        wish_list = WishList("Читаю", 1, storage=self.storage)
        self.assertEqual(wish_list.user_id, 1)
        with self.assertRaises(AttributeError):
            wish_list.user_id = 2

    def test_loaded_empty_list_does_not_read_storage(self):
        wish_list = WishList("Читаю", 1, storage=self.storage, books=())
        self.assertEqual(tuple(wish_list.get_books()), ())
        self.storage.get_wish_list.assert_not_called()

    def test_lazy_list_loads_once_and_preserves_order(self):
        self.storage.get_wish_list.return_value = WishList(
            "Читаю", 1, storage=self.storage, books=[self.first, self.second],
        )
        wish_list = WishList("Читаю", 1, storage=self.storage, books=None)
        self.assertEqual(
            tuple(book.id for book in (*wish_list.get_books(), *wish_list.get_books())),
            (7, 8, 7, 8),
        )
        self.storage.get_wish_list.assert_called_once_with(1, "Читаю")

    def test_lazy_load_rejects_different_identity(self):
        for name, user_id in (("Другое", 1), ("Читаю", 2)):
            with self.subTest(name=name, user_id=user_id):
                self.storage.get_wish_list.return_value = WishList(
                    name, user_id, storage=self.storage, books=[self.first],
                )
                with self.assertRaises(ValueError):
                    WishList("Читаю", 1, storage=self.storage, books=None).get_books()

    def test_constructor_deduplicates_book_ids_in_order(self):
        duplicate = BookDescription(7, 0)
        wish_list = WishList(
            "Читаю", 1, storage=self.storage, books=[self.first, self.second, duplicate],
        )
        self.assertEqual(tuple(wish_list.get_books()), (self.first, self.second))

    def test_add_book_ignores_duplicate_id(self):
        wish_list = WishList("Читаю", 1, storage=self.storage, books=[self.first])
        wish_list.add_book_description(BookDescription(7, 0))
        self.assertEqual(tuple(book.id for book in wish_list.get_books()), (7,))

    def test_add_book_after_lazy_load_keeps_existing_books(self):
        self.storage.get_wish_list.return_value = WishList(
            "Читаю", 1, storage=self.storage, books=[self.first],
        )
        wish_list = WishList("Читаю", 1, storage=self.storage, books=None)
        wish_list.add_book_description(self.second)
        self.assertEqual(tuple(book.id for book in wish_list.get_books()), (7, 8))
        self.storage.get_wish_list.assert_called_once_with(1, "Читаю")

    def test_remove_book_matches_id(self):
        wish_list = WishList(
            "Читаю", 1, storage=self.storage, books=[self.first, self.second],
        )
        wish_list.remove_book_description(BookDescription(7, 0))
        self.assertEqual(tuple(book.id for book in wish_list.get_books()), (8,))

    def test_remove_missing_book_is_noop(self):
        wish_list = WishList("Читаю", 1, storage=self.storage, books=[self.first])
        wish_list.remove_book_description(self.second)
        self.assertEqual(tuple(book.id for book in wish_list.get_books()), (7,))

    def test_remove_book_after_lazy_load(self):
        self.storage.get_wish_list.return_value = WishList(
            "Читаю", 1, storage=self.storage, books=[self.first, self.second],
        )
        wish_list = WishList("Читаю", 1, storage=self.storage, books=None)
        wish_list.remove_book_description(BookDescription(7, 0))
        self.assertEqual(tuple(book.id for book in wish_list.get_books()), (8,))
        self.storage.get_wish_list.assert_called_once_with(1, "Читаю")

    def test_remove_list_delegates_to_storage(self):
        wish_list = WishList("Читаю", 1, storage=self.storage)
        wish_list.remove()
        self.storage.delete.assert_called_once_with(wish_list)
        self.storage.get_wish_list.assert_not_called()

    def test_add_first_book_to_loaded_empty_list(self):
        wish_list = WishList("Читаю", 1, storage=self.storage, books=())
        wish_list.add_book_description(self.first)
        self.assertEqual(tuple(wish_list.get_books()), (self.first,))
        self.storage.get_wish_list.assert_not_called()

    def test_remove_only_book_leaves_loaded_list_empty(self):
        wish_list = WishList("Читаю", 1, storage=self.storage, books=[self.first])
        wish_list.remove_book_description(self.first)
        self.assertEqual(tuple(wish_list.get_books()), ())
        self.storage.get_wish_list.assert_not_called()

    def test_remove_lazy_list_without_loading_books(self):
        wish_list = WishList("Читаю", 1, storage=self.storage, books=None)
        wish_list.remove()
        self.storage.delete.assert_called_once_with(wish_list)
        self.storage.get_wish_list.assert_not_called()
