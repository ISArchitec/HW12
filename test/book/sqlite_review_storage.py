import unittest
from unittest.mock import patch

from book import ModerationStatus, Review
from book.sqlite_review_storage import SQLiteReviewStorage
from database.review_record import ReviewRecord


class SQLiteReviewStorageTest(unittest.TestCase):
    def setUp(self):
        with patch("database.reviews.initialize"):
            self.storage = SQLiteReviewStorage()

    @patch("database.reviews.get_review")
    def test_get_review_maps_published_record(self, get):
        get.return_value = ReviewRecord(3, 7, "Текст", 4, 9, "Accepted")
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

    @patch("database.reviews.save", return_value=11)
    def test_save_maps_new_review_to_record_and_assigns_id(self, save):
        review = Review(0, "Текст", 4, 9, ModerationStatus.NEW, book_description_id=7)
        self.storage.save(review)
        save.assert_called_once_with(ReviewRecord(0, 7, "Текст", 4, 9, "New"))
        self.assertEqual(review.id, 11)

    @patch("database.reviews.save", side_effect=OSError)
    def test_failed_save_leaves_review_unsaved(self, save):
        review = Review(0, "Текст", 4, 9, ModerationStatus.NEW, book_description_id=7)
        with self.assertRaises(OSError):
            self.storage.save(review)
        self.assertEqual(review.id, 0)
