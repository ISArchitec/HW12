import unittest
from unittest.mock import Mock

from account import IUserStorage
from application import RegisterScenario, ScenarioFactory


class ScenarioFactoryTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.factory = ScenarioFactory(self.users)

    def test_register_creates_scenario_without_writing_user(self):
        scenario = self.factory.create("register", ["Лея", "secret"])
        self.assertIsInstance(scenario, RegisterScenario)
        self.users.create_user.assert_not_called()

    def test_rejects_unknown_command(self):
        with self.assertRaises(ValueError):
            self.factory.create("unknown", ["Лея", "secret"])
