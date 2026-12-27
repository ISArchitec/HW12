import unittest
from unittest.mock import Mock

from account import IUserStorage, User
from application import IApplicationSubscriber
from application.own_reviews_scenario import OwnReviewsScenario
from book import IReviewStorage, Review


class OwnReviewsScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.subscriber = Mock(spec=IApplicationSubscriber)

    def test_requires_one_valid_user_id(self):
        for parameters in ([], ["0"], ["-1"], ["x"], [str(2**63)], ["9" * 4301]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                OwnReviewsScenario(self.users, parameters, self.subscriber)

    def test_sends_current_user_reviews_to_subscriber(self):
        reviews = (Review(11, book_description_id=7), Review(12, book_description_id=8))
        self.users.get_user_by_id.return_value = User("Лея", 42, reviews=reviews)
        OwnReviewsScenario(self.users, ["42"], self.subscriber).run()
        self.users.get_user_by_id.assert_called_once_with(42)
        self.assertEqual(tuple(self.subscriber.on_own_reviews_found.call_args.args[0]), reviews)

    def test_filter_returns_only_own_reviews_for_requested_book(self):
        reviews = (
            Review(11, book_description_id=7),
            Review(12, book_description_id=8),
            Review(13, book_description_id=7),
        )
        self.users.get_user_by_id.return_value = User("Лея", 42, reviews=reviews)
        OwnReviewsScenario(self.users, ["42", "7"], self.subscriber).run()
        self.users.get_user_by_id.assert_called_once_with(42)
        self.assertEqual(tuple(self.subscriber.on_own_reviews_found.call_args.args[0]), (reviews[0], reviews[2]))

    def test_filter_loads_book_id_from_id_only_review(self):
        storage = Mock(spec=IReviewStorage)
        storage.get_review.return_value = Review(11, book_description_id=7)
        review = Review(11, storage=storage)
        self.users.get_user_by_id.return_value = User("Лея", 42, reviews=[review])
        OwnReviewsScenario(self.users, ["42", "7"], self.subscriber).run()
        self.assertEqual(tuple(self.subscriber.on_own_reviews_found.call_args.args[0]), (review,))
        storage.get_review.assert_called_once_with(11)

    def test_filter_returns_empty_for_book_without_own_reviews(self):
        self.users.get_user_by_id.return_value = User(
            "Лея", 42, reviews=[Review(11, book_description_id=8)],
        )
        OwnReviewsScenario(self.users, ["42", "7"], self.subscriber).run()
        self.assertEqual(tuple(self.subscriber.on_own_reviews_found.call_args.args[0]), ())

    def test_rejects_invalid_book_filter(self):
        for parameters in (
            ["42", "0"], ["42", "-1"], ["42", "x"], ["42", str(2**63)],
            ["42", "9" * 4301], ["42", "7", "8"],
        ):
            with self.subTest(parameters=[value[:20] for value in parameters]), self.assertRaises(ValueError):
                OwnReviewsScenario(self.users, parameters, self.subscriber)

    def test_filter_does_not_read_another_users_reviews(self):
        own = Review(11, user_id=42, book_description_id=7)
        foreign = Review(12, user_id=43, book_description_id=7)
        accounts = {42: User("Лея", 42, reviews=[own]), 43: User("Хан", 43, reviews=[foreign])}
        self.users.get_user_by_id.side_effect = accounts.get
        OwnReviewsScenario(self.users, ["42", "7"], self.subscriber).run()
        self.users.get_user_by_id.assert_called_once_with(42)
        self.assertEqual(tuple(self.subscriber.on_own_reviews_found.call_args.args[0]), (own,))

    def test_missing_user_denies_history(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            OwnReviewsScenario(self.users, ["42"], self.subscriber).run()
        self.subscriber.on_own_reviews_found.assert_not_called()
