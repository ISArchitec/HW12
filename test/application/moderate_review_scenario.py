import unittest
from unittest.mock import Mock

from application.moderate_review_scenario import ModerateReviewScenario
from book import IReviewStorage, ModerationStatus, Review


class ModerateReviewScenarioTest(unittest.TestCase):
    def setUp(self):
        self.reviews = Mock(spec=IReviewStorage)
        self.review = Review(11, "Текст", 4, 7, ModerationStatus.NEW, book_description_id=5)

    def scenario(self, *parameters: str) -> ModerateReviewScenario:
        return ModerateReviewScenario(self.reviews, list(parameters))

    def test_requires_at_least_three_parameters(self):
        for parameters in ((), ["42"], ["42", "11"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_ids(self):
        for index in range(2):
            for value in ("", "-1", "0", "abc", str(2**63)):
                parameters = ["42", "11", "accept"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_rejects_unknown_action(self):
        with self.assertRaises(ValueError):
            self.scenario(["42", "11", "approve"]).run()

    def test_rejects_decline_without_reason(self):
        with self.assertRaises(ValueError):
            self.scenario(["42", "11", "decline"]).run()

    def test_unknown_review_raises(self):
        self.reviews.get_reviews_for.return_value = []
        with self.assertRaises(KeyError):
            self.scenario("42", "11", "accept").run()

    def test_accepts_review(self):
        self.reviews.get_reviews_for.return_value = [self.review]
        self.scenario("42", "11", "accept").run()
        self.assertIs(self.review.get_moderation_status(), ModerationStatus.ACCEPTED)

    def test_declines_review(self):
        self.reviews.get_reviews_for.return_value = [self.review]
        self.scenario("42", "11", "decline", "Не по теме.").run()
        self.assertIs(self.review.get_moderation_status(), ModerationStatus.DECLINED)
