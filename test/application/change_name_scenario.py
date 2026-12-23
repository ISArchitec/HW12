import unittest
from unittest.mock import Mock, patch

from account import IUserStorage, User
from application.change_name_scenario import ChangeNameScenario


class ChangeNameScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.digest = bytes(range(64))
        self.current_hash = f"scrypt$32768$8$3${bytes(16).hex()}${self.digest.hex()}"
        self.user = User(name="Лея", id=17, password_hash=self.current_hash)
        self.users.get_user.return_value = self.user
        self.load_hash = Mock(return_value=self.current_hash)
        self.users.save.return_value = None
        self.scenario = ChangeNameScenario(
            self.users, ["Лея", "secret", "  Рей  "], self.load_hash
        )

    def test_requires_account_current_password_and_new_name(self):
        for parameters in (
            [], ["Лея", "secret"], ["Лея", "secret", "Рей", "extra"],
            ["", "secret", "Рей"], ["Лея", "", "Рей"], ["Лея", "secret", " \t"],
            ["Лея", "secret", "  Лея "],
        ):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                ChangeNameScenario(self.users, parameters, self.load_hash)

    def test_rename_uses_verified_user_id_and_trimmed_name(self):
        saved = []
        self.users.save.side_effect = lambda user: saved.append((user.id, user.name, user.password_hash))
        with patch("hashlib.scrypt", return_value=self.digest):
            self.scenario.run()
        self.users.save.assert_called_once_with(self.user)
        self.assertEqual(saved, [(17, "Рей", self.current_hash)])

    def test_wrong_password_skips_rename(self):
        with patch("hashlib.scrypt", return_value=bytes(64)), self.assertRaises(PermissionError):
            self.scenario.run()
        self.users.save.assert_not_called()

    def test_propagates_permission_error_from_save(self):
        self.users.save.side_effect = PermissionError
        with patch("hashlib.scrypt", return_value=self.digest), self.assertRaises(PermissionError):
            self.scenario.run()

    def test_name_conflict_is_reported_to_caller(self):
        self.users.save.side_effect = FileExistsError
        with patch("hashlib.scrypt", return_value=self.digest), self.assertRaises(FileExistsError):
            self.scenario.run()
