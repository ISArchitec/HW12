import unittest
from unittest.mock import Mock

from book import IReviewStorage, ModerationStatus, Review


class ReviewTest(unittest.TestCase):
    def test_rating_is_optional_and_includes_both_limits(self):
        for rating in (None, 1, 5):
            with self.subTest(rating=rating):
                self.assertEqual(Review(1, rating=rating).rating, rating)

    def test_rejects_out_of_range_ratings(self):
        for rating in (0, 6):
            with self.subTest(rating=rating), self.assertRaises(ValueError):
                Review(1, rating=rating)

    def test_known_rating_does_not_load_text(self):
        storage = Mock(spec=IReviewStorage)
        review = Review(3, rating=4, storage=storage)
        self.assertEqual((review.id, review.rating), (3, 4))
        storage.get_review.assert_not_called()

    def test_missing_fields_are_loaded_once_even_for_anonymous_review(self):
        storage = Mock(spec=IReviewStorage)
        storage.get_review.return_value = Review(3, "Текст", 4, None, ModerationStatus.ACCEPTED)
        review = Review(3, storage=storage)
        self.assertEqual(
            (review.text, review.rating, review.user_id, review.get_moderation_status()),
            ("Текст", 4, None, ModerationStatus.ACCEPTED),
        )
        storage.get_review.assert_called_once_with(3)

    def test_book_description_id_returns_known_book(self):
        review = Review(9, book_description_id=42)
        self.assertEqual(review.book_description_id, 42)

    def test_known_book_description_id_does_not_load_storage(self):
        storage = Mock(spec=IReviewStorage)
        review = Review(9, book_description_id=42, storage=storage)
        self.assertEqual(review.book_description_id, 42)
        storage.get_review.assert_not_called()

    def test_book_description_id_loads_reference_once(self):
        storage = Mock(spec=IReviewStorage)
        storage.get_review.return_value = Review(9, book_description_id=42)
        review = Review(9, storage=storage)
        self.assertEqual((review.book_description_id, review.book_description_id), (42, 42))
        storage.get_review.assert_called_once_with(9)

    def test_book_description_id_can_be_missing_on_incomplete_review(self):
        review = Review(9)
        self.assertIsNone(review.book_description_id)

    def test_book_description_id_is_read_only(self):
        review = Review(9, book_description_id=42)
        with self.assertRaises(AttributeError):
            review.book_description_id = 43

    def test_accepted_review_requires_text_and_rating(self):
        for text, rating in ((None, 5), ("", 5), ("\u2003", 5), ("Отзыв", None)):
            with self.subTest(text=text, rating=rating), self.assertRaises(ValueError):
                Review(3, text, rating, moderation_status=ModerationStatus.ACCEPTED)

    def test_reading_status_first_loads_pending_or_declined_review_once(self):
        for status in (ModerationStatus.NEW, ModerationStatus.DECLINED):
            with self.subTest(status=status):
                storage = Mock(spec=IReviewStorage)
                storage.get_review.return_value = Review(9, "Отзыв", 5, 17, status)
                review = Review(9, storage=storage)
                self.assertEqual((review.get_moderation_status(), review.text, review.rating), (status, "Отзыв", 5))
                storage.get_review.assert_called_once_with(9)
