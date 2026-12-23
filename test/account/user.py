import unittest
from unittest.mock import Mock

from account import IUserStorage, User


class UserTest(unittest.TestCase):
    def test_id_is_read_only(self):
        user = User(name="Лея", id=17)
        with self.assertRaises(AttributeError):
            user.id = 42

    def test_password_hash_defaults_to_none(self):
        self.assertIsNone(User(name="Лея", id=17).password_hash)

    def test_name_and_password_hash_can_be_changed(self):
        user = User(name="Лея", id=17, password_hash="old")
        user.name = "Рей"
        user.password_hash = "new"
        self.assertEqual((user.id, user.name, user.password_hash), (17, "Рей", "new"))

    def test_remove_delegates_to_storage(self):
        storage = Mock(spec=IUserStorage)
        user = User(name="Лея", id=17, storage=storage)
        user.remove()
        storage.remove.assert_called_once_with(user)
