import unittest
from unittest.mock import Mock

from account import IUserStorage, User
from book import BookDescription, IReviewStorage, ModerationStatus, Review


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

    def test_add_review_appends_one_new_review_owned_by_user(self):
        previous = Review(9, "Первый", 4, 17, ModerationStatus.ACCEPTED)
        user = User("Лея", 17, reviews=(previous,))
        self.assertTrue(user.add_review("  Текст  ", 5, BookDescription(7, 42)))
        first, review = user.get_reviews()
        self.assertEqual(
            (first, review.id, review.user_id, review.text, review.rating, review.get_moderation_status()),
            (previous, 0, 17, "Текст", 5, ModerationStatus.NEW),
        )

    def test_invalid_reviews_never_enter_history(self):
        user = User("Лея", 17)
        for text, rating in ((" ", 5), ("Текст", 0), ("Текст", 6)):
            with self.subTest(text=text, rating=rating):
                self.assertFalse(user.add_review(text, rating, BookDescription(7, 42)))
        self.assertEqual(user.get_reviews(), ())

    def test_adding_review_does_not_load_or_replace_existing_reviews(self):
        storage = Mock(spec=IReviewStorage)
        previous = Review(9, storage=storage)
        user = User("Лея", 17, reviews=[previous])
        user.add_review("Новый", 5, BookDescription(7, 42))
        self.assertEqual([review.id for review in user.get_reviews()], [9, 0])
        storage.get_review.assert_not_called()
