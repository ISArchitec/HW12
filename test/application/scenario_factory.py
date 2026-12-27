import unittest
from unittest.mock import Mock

from account import IUserStorage
from application import IApplicationSubscriber, RegisterScenario, ScenarioFactory
from application.add_review_scenario import AddReviewScenario
from application.change_name_scenario import ChangeNameScenario
from application.change_password_scenario import ChangePasswordScenario
from application.delete_review_scenario import DeleteReviewScenario
from application.login_scenario import LoginScenario
from application.manage_wish_lists_scenario import ManageWishListsScenario
from application.open_book_scenario import OpenBookScenario
from application.own_reviews_scenario import OwnReviewsScenario
from application.search_books_scenario import SearchBooksScenario
from book import IBookStorage, IReviewStorage
from book.i_wish_list_storage import IWishListStorage
from order import IOfferStorage


class ScenarioFactoryTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.load_password_hash = Mock()
        self.books = Mock(spec=IBookStorage)
        self.wish_lists = Mock(spec=IWishListStorage)
        self.factory = ScenarioFactory(
            self.users, self.load_password_hash, self.books, Mock(spec=IOfferStorage),
            Mock(spec=IApplicationSubscriber), Mock(spec=IReviewStorage), self.wish_lists,
        )

    def test_add_review_creates_scenario_without_loading_user(self):
        scenario = self.factory.create("add_review", ["17", "7", "Текст", "5"])
        self.assertIsInstance(scenario, AddReviewScenario)
        self.users.get_user_by_id.assert_not_called()

    def test_open_book_creates_scenario_without_loading_book(self):
        scenario = self.factory.create("open_book", ["1"])
        self.assertIsInstance(scenario, OpenBookScenario)
        self.books.get_book_description.assert_not_called()

    def test_search_books_creates_scenario_without_querying_storage(self):
        scenario = self.factory.create("search_books", ["Толстой"])
        self.assertIsInstance(scenario, SearchBooksScenario)
        self.books.find.assert_not_called()

    def test_register_creates_scenario_without_writing_user(self):
        scenario = self.factory.create("register", ["Лея", "secret"])
        self.assertIsInstance(scenario, RegisterScenario)
        self.users.create_user.assert_not_called()

    def test_login_creates_scenario_without_loading_credentials(self):
        scenario = self.factory.create("login", ["Лея", "secret"])
        self.assertIsInstance(scenario, LoginScenario)
        self.load_password_hash.assert_not_called()

    def test_profile_commands_create_scenarios_without_loading_credentials(self):
        for command, expected in (("change_name", ChangeNameScenario), ("change_password", ChangePasswordScenario)):
            with self.subTest(command=command):
                self.assertIsInstance(self.factory.create(command, ["Лея", "secret", "new"]), expected)
        self.load_password_hash.assert_not_called()

    def test_rejects_unknown_command(self):
        with self.assertRaises(ValueError):
            self.factory.create("unknown", ["Лея", "secret"])

    def test_creates_own_reviews_and_delete_review_scenarios(self):
        self.assertIsInstance(self.factory.create("own_reviews", ["42"]), OwnReviewsScenario)
        self.assertIsInstance(self.factory.create("delete_review", ["42", "11"]), DeleteReviewScenario)

    def test_wish_list_actions_create_scenarios_without_loading_user(self):
        for parameters in (
            ["42", "list"], ["42", "create", "Позже"], ["42", "add", "Позже", "7"],
            ["42", "remove_book", "Позже", "7"], ["42", "delete", "Позже"],
        ):
            with self.subTest(parameters=parameters):
                self.assertIsInstance(self.factory.create("wish_lists", parameters), ManageWishListsScenario)
        self.assertEqual((self.users.mock_calls, self.books.mock_calls, self.wish_lists.mock_calls), ([], [], []))

    def test_invalid_wish_list_commands_fail_before_loading_user(self):
        for parameters in (["42", "unknown"], ["42", "add", "Позже"], ["0", "list"], []):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.factory.create("wish_lists", parameters)
        self.users.get_user_by_id.assert_not_called()
