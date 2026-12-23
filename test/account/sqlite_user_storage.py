import unittest
from unittest.mock import patch

from account import User
from account.sqlite_user_storage import SQLiteUserStorage
from database import UserCredentials, UserRecord


class SQLiteUserStorageTest(unittest.TestCase):
    def setUp(self):
        with patch("database.initialize"):
            self.storage = SQLiteUserStorage()

    @patch("database.insert_user")
    def test_create_maps_credentials_and_returns_domain_user(self, insert):
        insert.return_value = UserRecord(id=42, name="Лея")
        user = self.storage.create_user("Лея", "encoded")
        insert.assert_called_once_with(UserCredentials(name="Лея", password_hash="encoded"))
        self.assertEqual((user.id, user.name, user.password_hash), (42, "Лея", "encoded"))

    @patch("database.insert_user", return_value=None)
    def test_create_returns_none_for_duplicate_name(self, insert):
        self.assertIsNone(self.storage.create_user("Лея", "encoded"))

    @patch("database.find_user")
    def test_lookup_maps_credentials_and_returns_domain_user(self, find):
        find.return_value = UserRecord(id=42, name="Лея")
        user = self.storage.get_user("Лея", "encoded")
        find.assert_called_once_with(UserCredentials(name="Лея", password_hash="encoded"))
        self.assertEqual((user.id, user.name, user.password_hash), (42, "Лея", "encoded"))

    @patch("database.find_user", return_value=None)
    def test_lookup_returns_none_for_unknown_credentials(self, find):
        self.assertIsNone(self.storage.get_user("Лея", "wrong"))

    @patch("database.save_user")
    def test_save_uses_id_and_current_credentials(self, save):
        user = User(id=42, name="Лея")
        user.name = "Рей"
        user.password_hash = "new"
        self.assertIsNone(self.storage.save(user))
        save.assert_called_once_with(42, UserCredentials("Рей", "new"))

    @patch("database.save_user", side_effect=FileExistsError)
    def test_save_reports_duplicate_name(self, save):
        with self.assertRaises(FileExistsError):
            self.storage.save(User(id=42, name="Лея", password_hash="encoded"))

    @patch("database.save_user")
    def test_save_rejects_missing_password_hash(self, save):
        user = User(id=42, name="Лея")
        with self.assertRaises(PermissionError):
            self.storage.save(user)
        save.assert_not_called()
