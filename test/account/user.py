import unittest

from account import User


class UserTest(unittest.TestCase):
    def test_name_and_id_are_read_only(self):
        user = User(name="Лея", id=17)
        with self.assertRaises(AttributeError):
            user.name = "Люк"
        with self.assertRaises(AttributeError):
            user.id = 42
