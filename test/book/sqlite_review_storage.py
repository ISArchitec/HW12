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

    @patch("database.reviews.delete")
    def test_delete_supplies_review_and_author_ids_for_unpublished_review(self, delete):
        for state in (ModerationStatus.NEW, ModerationStatus.DECLINED):
            with self.subTest(state=state):
                delete.reset_mock()
                self.storage.delete(Review(11, "Текст", 5, 42, state))
                delete.assert_called_once_with(11, 42)

    @patch("database.reviews.delete")
    def test_delete_rejects_missing_author_or_status_and_published_reviews(self, delete):
        for author, state in ((None, ModerationStatus.NEW), (42, None), (42, ModerationStatus.ACCEPTED)):
            with self.subTest(author=author, state=state), self.assertRaises(PermissionError):
                self.storage.delete(Review(11, "Текст", 5, author, state))
        delete.assert_not_called()
