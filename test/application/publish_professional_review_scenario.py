import unittest
from unittest.mock import Mock

from application.publish_professional_review_scenario import PublishProfessionalReviewScenario
from book import BookDescription, IBookStorage
from catalog import IProfessionalReviewStorage, ProfessionalReviewer


class PublishProfessionalReviewScenarioTest(unittest.TestCase):
    def setUp(self):
        self.reviews = Mock(spec=IProfessionalReviewStorage)
        self.books = Mock(spec=IBookStorage)
        self.book = BookDescription(7, storage=self.books)

    def scenario(self, *parameters: str) -> PublishProfessionalReviewScenario:
        return PublishProfessionalReviewScenario(self.reviews, self.books, list(parameters))

    def test_requires_exactly_three_parameters(self):
        for parameters in ((), ["42"], ["42", "7"], ["42", "7", "text", "extra"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_ids(self):
        for index in range(2):
            for value in ("", "-1", "0", "abc", str(2**63)):
                parameters = ["42", "7", "Текст"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_rejects_blank_text(self):
        with self.assertRaises(ValueError):
            self.scenario(["42", "7", " "]).run()

    def test_publishes_review(self):
        reviewer = ProfessionalReviewer(42, storage=self.reviews)
        self.reviews.save_review.side_effect = lambda review: review.set_id(3)
        result = self.scenario("42", "7", "Отличная книга.").run()
        self.reviews.save_review.assert_called_once()
        saved = self.reviews.save_review.call_args.args[0]
        self.assertEqual(saved.reviewer_id, 42)
        self.assertEqual(saved.book_description_id, 7)
        self.assertEqual(saved.status, "New")
        self.assertIn("3", result)
