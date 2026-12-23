import unittest
from unittest.mock import Mock, patch

from account import IUserStorage, User
from application.change_password_scenario import ChangePasswordScenario


class ChangePasswordScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.digest = bytes(range(64))
        self.current_hash = f"scrypt$32768$8$3${bytes(16).hex()}${self.digest.hex()}"
        self.user = User(name="Лея", id=17, password_hash=self.current_hash)
        self.users.get_user.return_value = self.user
        self.load_hash = Mock(return_value=self.current_hash)
        self.users.save.return_value = None
        self.scenario = ChangePasswordScenario(
            self.users, ["Лея", "secret", " new "], self.load_hash
        )

    def test_requires_account_current_password_and_new_password(self):
        for parameters in (
            [], ["Лея", "secret"], ["Лея", "secret", "new", "extra"],
            ["", "secret", "new"], ["Лея", "", "new"], ["Лея", "secret", " \t"],
            ["Лея", "secret", "secret"],
        ):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                ChangePasswordScenario(self.users, parameters, self.load_hash)

    def test_password_change_uses_new_salt_and_preserves_spaces(self):
        salt = bytes(range(16))
        digest = bytes(reversed(range(64)))
        with (
            patch("secrets.token_bytes", return_value=salt),
            patch("hashlib.scrypt", side_effect=[self.digest, digest]) as scrypt,
        ):
            self.scenario.run()
        self.assertEqual((scrypt.call_args.args[0], scrypt.call_args.kwargs["salt"]), (b" new ", salt))

    def test_password_change_saves_user_with_new_hash(self):
        salt = bytes(range(16))
        digest = bytes(reversed(range(64)))
        saved = []
        self.users.save.side_effect = lambda user: saved.append((user.id, user.name, user.password_hash))
        with (
            patch("secrets.token_bytes", return_value=salt),
            patch("hashlib.scrypt", side_effect=[self.digest, digest]),
        ):
            self.scenario.run()
        self.users.save.assert_called_once_with(self.user)
        expected_hash = f"scrypt$32768$8$3${salt.hex()}${digest.hex()}"
        self.assertEqual(saved, [(17, "Лея", expected_hash)])

    def test_wrong_password_skips_update(self):
        with patch("hashlib.scrypt", return_value=bytes(64)), self.assertRaises(PermissionError):
            self.scenario.run()
        self.users.save.assert_not_called()

    def test_hash_failure_skips_update(self):
        with patch("hashlib.scrypt", side_effect=[self.digest, ValueError]), self.assertRaises(RuntimeError):
            self.scenario.run()
        self.users.save.assert_not_called()

    def test_propagates_permission_error_from_save(self):
        self.users.save.side_effect = PermissionError
        with patch("hashlib.scrypt", return_value=self.digest), self.assertRaises(PermissionError):
            self.scenario.run()
