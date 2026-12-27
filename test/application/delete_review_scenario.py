import unittest
from unittest.mock import Mock

from account import IUserStorage, User
from application.delete_review_scenario import DeleteReviewScenario
from book import IReviewStorage, ModerationStatus, Review


class DeleteReviewScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.users.get_user_by_id.return_value = User("Лея", 42)
        self.reviews = Mock(spec=IReviewStorage)
        self.scenario = DeleteReviewScenario(self.users, self.reviews, ["42", "11"])

    def test_requires_user_and_review_ids(self):
        for parameters in ([], ["42"], ["0", "11"], ["42", "0"], ["42", "x"], ["42", str(2**63)]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                DeleteReviewScenario(self.users, self.reviews, parameters)

    def test_deletes_only_requested_unpublished_review(self):
        for state in (ModerationStatus.NEW, ModerationStatus.DECLINED):
            with self.subTest(state=state):
                self.reviews.reset_mock()
                review = Review(11, "Текст", 5, 42, state)
                self.reviews.get_review.return_value = review
                self.scenario.run()
                self.reviews.get_review.assert_called_once_with(11)
                self.reviews.delete.assert_called_once_with(review)

    def test_denies_foreign_or_published_review(self):
        for author, state in ((43, ModerationStatus.NEW), (43, ModerationStatus.DECLINED),
                              (42, ModerationStatus.ACCEPTED)):
            self.reviews.get_review.return_value = Review(11, "Текст", 5, author, state)
            with self.subTest(author=author, state=state), self.assertRaises(PermissionError):
                self.scenario.run()
        self.reviews.delete.assert_not_called()

    def test_missing_review_prevents_delete(self):
        self.reviews.get_review.side_effect = KeyError
        with self.assertRaises(KeyError):
            self.scenario.run()
        self.reviews.delete.assert_not_called()

    def test_missing_user_prevents_lookup(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            self.scenario.run()
        self.reviews.get_review.assert_not_called()
