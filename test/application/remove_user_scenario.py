import unittest
from unittest.mock import Mock, patch

from account import IUserStorage, User
from application.remove_user_scenario import RemoveUserScenario


class RemoveUserScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.user = Mock(spec=User)
        self.users.get_user.return_value = self.user
        self.digest = bytes(range(64))
        self.stored_hash = f"scrypt$32768$8$3${bytes(16).hex()}${self.digest.hex()}"
        self.load_hash = Mock(return_value=self.stored_hash)
        self.scenario = RemoveUserScenario(self.users, ["Лея", "secret"], self.load_hash)

    def test_requires_name_and_password(self):
        for parameters in ([], ["Лея"], ["Лея", "secret", "extra"], [" ", "secret"], ["Лея", ""]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                RemoveUserScenario(self.users, parameters, self.load_hash)

    def test_removes_verified_user(self):
        with patch("hashlib.scrypt", return_value=self.digest):
            self.scenario.run()
        self.users.get_user.assert_called_once_with("Лея", self.stored_hash)
        self.user.remove.assert_called_once_with()

    def test_wrong_password_prevents_removal(self):
        with patch("hashlib.scrypt", return_value=bytes(64)), self.assertRaises(PermissionError):
            self.scenario.run()
        self.user.remove.assert_not_called()
