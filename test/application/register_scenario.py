import unittest
from unittest.mock import Mock, patch

from account import IUserStorage, User
from application import RegisterScenario


class RegisterScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.scenario = RegisterScenario(self.users, ["Лея", "secret"])

    def test_register_requires_a_list(self):
        for parameters in (None, "ab", ("Лея", "secret")):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                RegisterScenario(self.users, parameters)

    def test_register_requires_two_parameters(self):
        for parameters in ([], ["Лея"], ["Лея", "secret", "extra"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                RegisterScenario(self.users, parameters)

    def test_register_requires_nonblank_strings(self):
        for index in (0, 1):
            for value in ("", " \t", None, 123, False, [], {}):
                parameters = ["Лея", "secret"]
                parameters[index] = value
                with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                    RegisterScenario(self.users, parameters)

    def test_registration_trims_only_the_name(self):
        with patch("hashlib.scrypt", return_value=b"digest") as scrypt:
            RegisterScenario(self.users, [" Лея ", " secret "]).run()
        self.assertEqual(self.users.create_user.call_args.args[0], "Лея")
        self.assertEqual(scrypt.call_args.args[0], b" secret ")

    def test_register_sends_salted_hash_and_returns_nothing(self):
        self.users.create_user.return_value = User(name="Лея", id=42)
        salt, digest = b"salt", b"digest"
        with (
            patch("secrets.token_bytes", return_value=salt),
            patch("hashlib.scrypt", return_value=digest),
        ):
            self.assertIsNone(self.scenario.run())
        expected_hash = f"scrypt$32768$8$3${salt.hex()}${digest.hex()}"
        self.users.create_user.assert_called_once_with("Лея", expected_hash)

    @patch("hashlib.scrypt", return_value=b"digest")
    def test_register_reports_duplicate_when_storage_returns_none(self, scrypt):
        self.users.create_user.return_value = None
        with self.assertRaises(ValueError):
            self.scenario.run()

    def test_hash_failure_skips_storage(self):
        for error in (ValueError, MemoryError):
            with self.subTest(error=error), patch("hashlib.scrypt", side_effect=error):
                with self.assertRaises(RuntimeError):
                    self.scenario.run()
                self.users.create_user.assert_not_called()
