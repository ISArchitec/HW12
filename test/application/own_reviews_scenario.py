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
        for parameters in ([], ["0"], ["-1"], ["x"], ["1", "2"], [str(2**63)]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                OwnReviewsScenario(self.users, parameters, self.subscriber)

    def test_sends_current_user_reviews_to_subscriber(self):
        storage = Mock(spec=IReviewStorage)
        reviews = (Review(11, storage=storage), Review(12, storage=storage))
        self.users.get_user_by_id.return_value = User("Лея", 42, reviews=reviews)
        OwnReviewsScenario(self.users, ["42"], self.subscriber).run()
        self.users.get_user_by_id.assert_called_once_with(42)
        self.assertEqual(tuple(self.subscriber.on_own_reviews_found.call_args.args[0]), reviews)

    def test_missing_user_denies_history(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            OwnReviewsScenario(self.users, ["42"], self.subscriber).run()
        self.subscriber.on_own_reviews_found.assert_not_called()
