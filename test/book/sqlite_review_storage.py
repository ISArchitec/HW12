import unittest
from unittest.mock import patch

from book import ModerationStatus
from book.sqlite_review_storage import SQLiteReviewStorage
from database.review_record import ReviewRecord


class SQLiteReviewStorageTest(unittest.TestCase):
    def setUp(self):
        with patch("database.reviews.initialize"):
            self.storage = SQLiteReviewStorage()

    @patch("database.reviews.get_review")
    def test_get_review_maps_published_record(self, get):
        get.return_value = ReviewRecord(3, 7, "Текст", 4, 9)
        review = self.storage.get_review(3)
        self.assertEqual(
            (review.id, review.text, review.rating, review.user_id, review.get_moderation_status()),
            (3, "Текст", 4, 9, ModerationStatus.ACCEPTED),
        )
        get.assert_called_once_with(3)

    @patch("database.reviews.get_review", side_effect=KeyError)
    def test_unavailable_review_raises_key_error(self, get):
        with self.assertRaises(KeyError):
            self.storage.get_review(3)
