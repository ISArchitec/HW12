import unittest
from unittest.mock import Mock

from account import IUserStorage, User
from application.manage_wish_lists_scenario import ManageWishListsScenario
from book import BookDescription, IBookStorage
from book.i_wish_list_storage import IWishListStorage
from book.wish_list import WishList


class ManageWishListsScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.wish_lists = Mock(spec=IWishListStorage)
        self.books = Mock(spec=IBookStorage)
        self.subscriber = Mock(spec=["on_wish_lists_found"])
        self.user = User("Лея", 42, "hash")
        self.users.get_user_by_id.return_value = self.user

    def scenario(self, *parameters: str) -> ManageWishListsScenario:
        return ManageWishListsScenario(
            self.users, self.wish_lists, self.books, list(parameters), self.subscriber,
        )

    def test_rejects_missing_malformed_and_overflowing_user_id(self):
        for parameters in ((), ("0", "list"), ("-1", "list"), ("x", "list"),
                           (str(2**63), "list"), ("9" * 4301, "list")):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_unknown_action_and_wrong_parameter_counts(self):
        for parameters in (("42", "unknown"), ("42", "list", "extra"),
                           ("42", "create"), ("42", "delete", "Позже", "extra"),
                           ("42", "add", "Позже"), ("42", "remove_book", "Позже")):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_blank_list_name_for_every_named_action(self):
        for action in ("create", "delete", "add", "remove_book"):
            parameters = ("42", action, " \t ") + (("7",) if action in ("add", "remove_book") else ())
            with self.subTest(action=action), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_invalid_book_id_for_add_and_remove(self):
        for action in ("add", "remove_book"):
            for book_id in ("0", "-1", "x", str(2**63), "9" * 4301):
                with self.subTest(action=action, book_id=book_id[:20]), self.assertRaises(ValueError):
                    self.scenario("42", action, "Позже", book_id)

    def test_list_sends_own_lazy_references_without_loading_books(self):
        reference = WishList("Позже", 42, storage=self.wish_lists, books=None)
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(reference,))
        self.scenario("42", "list").run()
        self.subscriber.on_wish_lists_found.assert_called_once_with((reference,))
        self.wish_lists.get_wish_list.assert_not_called()

    def test_missing_user_denies_every_action(self):
        self.users.get_user_by_id.return_value = None
        for parameters in (("42", "list"), ("42", "create", "Позже"),
                           ("42", "add", "Позже", "7"), ("42", "delete", "Позже")):
            with self.subTest(parameters=parameters), self.assertRaises(PermissionError):
                self.scenario(*parameters).run()
        self.users.save.assert_not_called()

    def test_create_adds_list_to_user_and_saves_user(self):
        self.scenario("42", "create", " Позже ").run()
        self.assertEqual([(item.name, item.user_id) for item in self.user.get_wish_lists()], [(" Позже ", 42)])
        self.users.save.assert_called_once_with(self.user)

    def test_named_actions_select_exact_name_when_other_name_differs_by_spaces(self):
        first = WishList("Позже", 42, storage=self.wish_lists)
        second = WishList(" Позже ", 42, storage=self.wish_lists)
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(first, second))
        self.scenario("42", "add", " Позже ", "7").run()
        self.wish_lists.save.assert_called_once_with(second)
        self.scenario("42", "delete", " Позже ").run()
        self.wish_lists.delete.assert_called_once_with(second)

    def test_duplicate_name_does_not_save_user(self):
        existing = WishList("Позже", 42, storage=self.wish_lists)
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(existing,))
        with self.assertRaises(FileExistsError):
            self.scenario("42", "create", "Позже").run()
        self.users.save.assert_not_called()

    def test_add_saves_selected_list_with_new_book_id(self):
        existing = WishList("Позже", 42, storage=self.wish_lists)
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(existing,))
        self.scenario("42", "add", "Позже", "7").run()
        self.assertEqual([book.id for book in existing.get_books()], [7])
        self.wish_lists.save.assert_called_once_with(existing)

    def test_add_uses_book_id_without_loading_book_contents(self):
        existing = WishList("Позже", 42, storage=self.wish_lists)
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(existing,))
        self.scenario("42", "add", "Позже", "7").run()
        self.assertEqual([book.id for book in existing.get_books()], [7])
        self.books.get_book_description.assert_not_called()

    def test_add_to_lazy_list_loads_existing_books_before_saving(self):
        reference = WishList("Позже", 42, storage=self.wish_lists, books=None)
        loaded = WishList("Позже", 42, storage=self.wish_lists, books=(BookDescription(3, 0),))
        self.wish_lists.get_wish_list.return_value = loaded
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(reference,))
        self.scenario("42", "add", "Позже", "7").run()
        self.assertEqual([book.id for book in reference.get_books()], [3, 7])
        self.wish_lists.get_wish_list.assert_called_once_with(42, "Позже")

    def test_remove_book_updates_and_saves_selected_list(self):
        existing = WishList("Позже", 42, storage=self.wish_lists,
                            books=(BookDescription(3, 0), BookDescription(7, 0)))
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(existing,))
        self.scenario("42", "remove_book", "Позже", "3").run()
        self.assertEqual([book.id for book in existing.get_books()], [7])
        self.wish_lists.save.assert_called_once_with(existing)

    def test_delete_uses_wish_list_remove_without_saving_user(self):
        existing = WishList("Позже", 42, storage=self.wish_lists)
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(existing,))
        self.scenario("42", "delete", "Позже").run()
        self.wish_lists.delete.assert_called_once_with(existing)
        self.users.save.assert_not_called()

    def test_missing_named_list_raises_key_error_without_saving(self):
        for action in ("add", "remove_book", "delete"):
            parameters = ("42", action, "Нет") + (("7",) if action != "delete" else ())
            with self.subTest(action=action), self.assertRaises(KeyError):
                self.scenario(*parameters).run()
        self.wish_lists.save.assert_not_called()

    def test_foreign_list_cannot_be_selected_by_own_user_id(self):
        foreign = WishList("Секрет", 43, storage=self.wish_lists)
        self.wish_lists.find.return_value = (foreign,)
        with self.assertRaises(KeyError):
            self.scenario("42", "delete", "Секрет").run()
        self.wish_lists.delete.assert_not_called()

    def test_storage_failure_is_propagated(self):
        existing = WishList("Позже", 42, storage=self.wish_lists)
        self.users.get_user_by_id.return_value = User("Лея", 42, wish_lists=(existing,))
        self.wish_lists.save.side_effect = OSError("offline")
        with self.assertRaises(OSError):
            self.scenario("42", "add", "Позже", "7").run()
