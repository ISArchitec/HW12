import unittest
from decimal import Decimal
from unittest.mock import Mock

from account import IUserStorage, User
from application import IApplicationSubscriber, RegisterScenario, ScenarioFactory
from application.add_to_cart_scenario import AddToCartScenario
from application.add_review_scenario import AddReviewScenario
from application.change_name_scenario import ChangeNameScenario
from application.change_password_scenario import ChangePasswordScenario
from application.delete_review_scenario import DeleteReviewScenario
from application.login_scenario import LoginScenario
from application.manage_support_requests_scenario import ManageSupportRequestsScenario
from application.manage_wish_lists_scenario import ManageWishListsScenario
from application.open_book_scenario import OpenBookScenario
from application.own_reviews_scenario import OwnReviewsScenario
from application.search_books_scenario import SearchBooksScenario
from book import BookDescription, IBookStorage, IReviewStorage
from book.i_wish_list_storage import IWishListStorage
from order import ICartStorage, IOfferStorage, IOrderStorage, IDeliveryStorage, IReturnStorage, Offer
from payment import IPaymentStorage
from catalog import ICatalogStorage
from support.i_support_request_storage import ISupportRequestStorage


class ScenarioFactoryTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.load_password_hash = Mock()
        self.books = Mock(spec=IBookStorage)
        self.wish_lists = Mock(spec=IWishListStorage)
        self.support_requests = Mock(spec=ISupportRequestStorage)
        self.carts = Mock(spec=ICartStorage)
        self.offers = Mock(spec=IOfferStorage)
        self.orders = Mock(spec=IOrderStorage)
        self.deliveries = Mock(spec=IDeliveryStorage)
        self.returns = Mock(spec=IReturnStorage)
        self.payments = Mock(spec=IPaymentStorage)
        self.catalogs = Mock(spec=ICatalogStorage)
        self.subscriber = Mock(spec=IApplicationSubscriber)
        self.factory = ScenarioFactory(
            self.users, self.load_password_hash, self.books, self.offers,
            self.subscriber, Mock(spec=IReviewStorage), self.wish_lists,
            support_requests=self.support_requests, carts=self.carts,
            orders=self.orders, deliveries=self.deliveries, returns=self.returns,
            payments=self.payments, catalogs=self.catalogs,
        )

    def test_add_to_cart_creates_scenario_without_loading_data(self):
        scenario = self.factory.create("add_to_cart", ["42", "7", "2"])
        self.assertIsInstance(scenario, AddToCartScenario)
        self.assertEqual((self.users.mock_calls, self.books.mock_calls, self.offers.mock_calls, self.carts.mock_calls),
                         ([], [], [], []))

    def test_invalid_add_to_cart_parameters_fail_before_loading_user(self):
        for parameters in ([], ["42", "7"], ["42", "7", "0"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.factory.create("add_to_cart", parameters)
        self.users.get_user_by_id.assert_not_called()

    def test_add_to_cart_uses_injected_cart_storage(self):
        book = BookDescription(7, 42, actual_offer_id=17)
        self.users.get_user_by_id.return_value = User("Лея", 42)
        self.books.get_book_description.return_value = book
        self.offers.get_offer.return_value = Offer(17, book, Decimal("12.50"), True, 5)
        self.factory.create("add_to_cart", ["42", "7", "2"]).run()
        self.carts.save.assert_called_once()
        saved = self.carts.save.call_args.args[0]
        self.assertEqual((saved.user_id, [(item.offer.id, item.quantity) for item in saved.get_items()]),
                         (42, [(17, 2)]))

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

    def test_support_request_actions_create_scenarios_without_loading_user(self):
        for parameters in (["42", "list"], ["42", "create", "Нужна помощь"]):
            with self.subTest(parameters=parameters):
                self.assertIsInstance(self.factory.create("support_requests", parameters), ManageSupportRequestsScenario)
        self.users.get_user_by_id.assert_not_called()

    def test_support_request_list_uses_injected_subscriber(self):
        self.users.get_user_by_id.return_value = User("Лея", 42, "hash")
        self.factory.create("support_requests", ["42", "list"]).run()
        self.subscriber.on_support_requests_found.assert_called_once_with(())
        self.support_requests.get_support_requests.assert_not_called()

    def test_support_request_create_uses_injected_storage(self):
        self.users.get_user_by_id.return_value = User("Лея", 42, "hash")
        self.factory.create("support_requests", ["42", "create", "Нужна помощь"]).run()
        self.support_requests.save.assert_called_once_with(self.users.get_user_by_id.return_value.get_support_requests()[0])

    def test_invalid_support_request_commands_fail_before_loading_user(self):
        for parameters in (
            [], ["42", "unknown"], ["42", "create"], ["42", "create", " "],
            ["42", "create", "Вопрос", "лишнее"], ["42", "list", "лишнее"],
            ["0", "list"], ["-1", "list"], ["٤٢", "list"], [str(2**63), "list"],
        ):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.factory.create("support_requests", parameters)
        self.users.get_user_by_id.assert_not_called()
