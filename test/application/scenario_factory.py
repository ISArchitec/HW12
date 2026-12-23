import unittest
from unittest.mock import Mock

from account import IUserStorage
from application import IApplicationSubscriber, RegisterScenario, ScenarioFactory
from application.change_name_scenario import ChangeNameScenario
from application.change_password_scenario import ChangePasswordScenario
from application.login_scenario import LoginScenario
from application.search_books_scenario import SearchBooksScenario
from book import IBookStorage


class ScenarioFactoryTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.load_password_hash = Mock()
        self.books = Mock(spec=IBookStorage)
        self.factory = ScenarioFactory(self.users, self.load_password_hash, self.books, Mock(spec=IApplicationSubscriber))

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
