import unittest
from unittest.mock import Mock, patch

from account import IUserStorage, User
from application.login_scenario import LoginScenario


class LoginScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.users.get_user.return_value = User(name="Лея", id=17)
        self.salt = bytes(range(16))
        self.digest = bytes(range(64))
        self.stored_hash = f"scrypt$32768$8$3${self.salt.hex()}${self.digest.hex()}"
        self.load_password_hash = Mock(return_value=self.stored_hash)

    def test_constructor_rejects_invalid_credentials(self):
        for parameters in ([], ["Лея"], ["Лея", "word", "extra"], [" ", "word"], ["Лея", ""]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                LoginScenario(self.users, parameters, self.load_password_hash)

    def test_login_uses_salt_for_trimmed_name_and_preserves_password(self):
        scenario = LoginScenario(self.users, [" Лея ", " secret "], self.load_password_hash)
        with patch("hashlib.scrypt", return_value=self.digest) as scrypt:
            scenario.run()
        self.load_password_hash.assert_called_once_with("Лея")
        self.assertEqual((scrypt.call_args.args[0], scrypt.call_args.kwargs["salt"]), (b" secret ", self.salt))

    def test_matching_password_loads_user_by_full_hash_without_returning_user(self):
        scenario = LoginScenario(self.users, ["Лея", "secret"], self.load_password_hash)
        with patch("hashlib.scrypt", return_value=self.digest):
            self.assertIsNone(scenario.run())
        self.users.get_user.assert_called_once_with("Лея", self.stored_hash)

    def test_wrong_password_is_rejected_before_loading_user(self):
        scenario = LoginScenario(self.users, ["Лея", "wrong"], self.load_password_hash)
        with patch("hashlib.scrypt", return_value=bytes(64)), self.assertRaises(PermissionError):
            scenario.run()
        self.users.get_user.assert_not_called()

    def test_login_uses_constant_time_comparison(self):
        scenario = LoginScenario(self.users, ["Лея", "secret"], self.load_password_hash)
        with (
            patch("hashlib.scrypt", return_value=self.digest),
            patch("hmac.compare_digest", return_value=False) as compare,
            self.assertRaises(PermissionError),
        ):
            scenario.run()
        compare.assert_called_once()

    def test_malformed_stored_hash_never_authenticates(self):
        for stored in ("", "scrypt$broken", self.stored_hash[:-1], self.stored_hash.replace("32768", "1")):
            with self.subTest(stored=stored), patch("hashlib.scrypt", return_value=self.digest):
                self.load_password_hash.return_value = stored
                scenario = LoginScenario(self.users, ["Лея", "secret"], self.load_password_hash)
                with self.assertRaises(PermissionError):
                    scenario.run()
                self.users.get_user.assert_not_called()

    def test_hash_failure_stops_login_before_loading_user(self):
        scenario = LoginScenario(self.users, ["Лея", "secret"], self.load_password_hash)
        with patch("hashlib.scrypt", side_effect=ValueError), self.assertRaises(RuntimeError):
            scenario.run()
        self.users.get_user.assert_not_called()

    def test_unknown_user_is_denied_without_registration(self):
        self.load_password_hash.return_value = None
        scenario = LoginScenario(self.users, ["Лея", "secret"], self.load_password_hash)
        with patch("hashlib.scrypt", return_value=self.digest), self.assertRaises(PermissionError):
            scenario.run()
        self.users.create_user.assert_not_called()

    def test_missing_user_after_matching_password_is_denied(self):
        self.users.get_user.return_value = None
        scenario = LoginScenario(self.users, ["Лея", "secret"], self.load_password_hash)
        with patch("hashlib.scrypt", return_value=self.digest), self.assertRaises(PermissionError):
            scenario.run()
        self.users.get_user.assert_called_once_with("Лея", self.stored_hash)
