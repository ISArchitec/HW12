import unittest
from unittest.mock import Mock

from account import IUserStorage, User
from application.add_review_scenario import AddReviewScenario
from book import BookDescription, IBookStorage, IReviewStorage, ModerationStatus, Review


class AddReviewScenarioTest(unittest.TestCase):
    def setUp(self):
        self.books = Mock(spec=IBookStorage)
        self.book = BookDescription(7, 42)
        self.books.get_book_description.return_value = self.book
        self.user = Mock(spec=User)
        self.user.add_review.return_value = True
        self.reviews = Mock(spec=IReviewStorage)
        self.new_review = Review(0, "Текст", 5, 17, ModerationStatus.NEW, book_description_id=7)
        self.user.get_reviews.return_value = (Review(11), self.new_review)
        self.users = Mock(spec=IUserStorage)
        self.users.get_user_by_id.return_value = self.user
        self.scenario = AddReviewScenario(self.books, self.users, self.reviews, ["17", "7", " Текст ", "5"])

    def test_requires_user_book_nonblank_text_and_valid_rating(self):
        for parameters in (
            [], ["17", "7", "ok"], ["17", "7", "ok", "1", "extra"],
            ["0", "7", "ok", "1"], ["17", "-1", "ok", "1"], ["17", "7", " ", "1"],
            ["17", "7", "ok", "0"], ["17", "7", "ok", "6"], ["17", "7", "ok", "1.5"],
        ):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                AddReviewScenario(self.books, self.users, self.reviews, parameters)

    def test_run_adds_trimmed_review_to_selected_book(self):
        self.assertEqual(self.scenario.run(), "Отзыв отправлен на проверку.")
        self.user.add_review.assert_called_once_with("Текст", 5, self.book)

    def test_run_loads_session_user_and_selected_book_by_id(self):
        self.scenario.run()
        self.users.get_user_by_id.assert_called_once_with(17)
        self.books.get_book_description.assert_called_once_with(7)

    def test_missing_user_denies_review(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            self.scenario.run()
        self.books.get_book_description.assert_not_called()

    def test_missing_book_prevents_review(self):
        self.books.get_book_description.side_effect = KeyError
        with self.assertRaises(KeyError):
            self.scenario.run()
        self.user.add_review.assert_not_called()

    def test_rejected_review_is_reported_as_invalid(self):
        self.user.add_review.return_value = False
        with self.assertRaises(ValueError):
            self.scenario.run()
        self.reviews.save.assert_not_called()

    def test_saves_only_the_appended_review(self):
        self.scenario.run()
        self.reviews.save.assert_called_once_with(self.new_review)

    def test_save_failure_propagates_to_caller(self):
        self.reviews.save.side_effect = OSError
        with self.assertRaises(OSError):
            self.scenario.run()
