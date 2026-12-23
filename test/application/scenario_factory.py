import unittest
from unittest.mock import Mock

from account import IUserStorage
from application import RegisterScenario, ScenarioFactory
from application.change_name_scenario import ChangeNameScenario
from application.change_password_scenario import ChangePasswordScenario
from application.login_scenario import LoginScenario


class ScenarioFactoryTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.load_password_hash = Mock()
        self.factory = ScenarioFactory(self.users, self.load_password_hash)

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
