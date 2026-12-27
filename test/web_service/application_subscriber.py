import json
import unittest
from decimal import Decimal
from unittest.mock import Mock

from book import BookDescription, IReviewStorage, ModerationStatus, Review
from order import Offer
from web_service.application_subscriber import ApplicationSubscriber
from web_service.book_details_response import BookDetailsResponse


class ApplicationSubscriberTest(unittest.TestCase):
    def test_response_contains_only_search_fields(self):
        subscriber = ApplicationSubscriber()
        book = BookDescription(7, 42, "Мир", "Автор", "Роман", "cover.png", 9, 17)
        subscriber.on_books_found(iter([book]))
        expected = {"id": 7, "title": "Мир", "author": "Автор", "category": "Роман",
                    "cover_file_name": "cover.png", "rating": None}
        self.assertEqual(json.loads(subscriber.book_search_response.to_json()), {"books": [expected]})

    def test_empty_result_replaces_previous_books(self):
        subscriber = ApplicationSubscriber()
        subscriber.on_books_found([BookDescription(7, 42)])
        self.assertEqual(len(subscriber.book_search_response.books), 1)
        subscriber.on_books_found(iter(()))
        self.assertEqual(subscriber.book_search_response.books, ())

    def test_opening_book_without_offer_returns_details_without_price(self):
        subscriber = ApplicationSubscriber()
        subscriber.on_book_opened(BookDescription(7, 42, "Мир", "Автор", "Роман", "cover.png"))
        expected = BookDetailsResponse(7, "Мир", "Автор", "Роман", "cover.png", None, False, ())
        self.assertEqual(subscriber.book_details_response, expected)

    def test_opening_offer_returns_book_details_with_fixed_point_price(self):
        subscriber = ApplicationSubscriber()
        book = BookDescription(7, 42, "Мир", "Автор", "Роман", "cover.png", actual_offer_id=17)
        for price, text in ((Decimal("19.90"), "19.90"), (Decimal("1E+3"), "1000"), (Decimal("0.00"), "0.00")):
            with self.subTest(price=price):
                subscriber.on_book_opened(Offer(17, book, price, True))
                expected = BookDetailsResponse(7, "Мир", "Автор", "Роман", "cover.png", text, True, ())
                self.assertEqual(subscriber.book_details_response, expected)

    def test_search_rounds_only_accepted_ratings(self):
        reviews = [
            Review(i, "Текст", rating, moderation_status=ModerationStatus.ACCEPTED)
            for i, rating in enumerate((4, 5, 5), start=1)
        ]
        reviews.append(Review(4, "Скрытый", 1, None, ModerationStatus.NEW))
        subscriber = ApplicationSubscriber()
        subscriber.on_books_found([BookDescription(7, 42, reviews=reviews)])
        self.assertEqual(subscriber.book_search_response.books[0]["rating"], 4.7)

    def test_details_show_only_complete_accepted_reviews_without_author_id(self):
        reviews = [
            Review(1, "Текст", 5, 42, ModerationStatus.ACCEPTED),
            Review(2, "Скрытый", 1, 42, ModerationStatus.NEW),
            Review(3, "Отклонён", 2, 42, ModerationStatus.DECLINED),
        ]
        subscriber = ApplicationSubscriber()
        subscriber.on_book_opened(BookDescription(7, 42, reviews=reviews))
        self.assertEqual(subscriber.book_details_response.reviews, ({"id": 1, "text": "Текст", "rating": 5},))

    def test_search_rounds_average_of_4_25_up_to_4_3(self):
        reviews = [
            Review(i, "Текст", rating, moderation_status=ModerationStatus.ACCEPTED)
            for i, rating in enumerate((4, 4, 4, 5), start=1)
        ]
        subscriber = ApplicationSubscriber()
        subscriber.on_books_found([BookDescription(7, 42, reviews=reviews)])
        self.assertEqual(subscriber.book_search_response.books[0]["rating"], 4.3)

    def test_own_reviews_load_pending_review_once_without_exposing_author(self):
        storage = Mock(spec=IReviewStorage)
        storage.get_review.return_value = Review(9, "Отзыв", 5, 17, ModerationStatus.NEW, book_description_id=42)
        subscriber = ApplicationSubscriber()
        subscriber.on_own_reviews_found([Review(9, storage=storage)])
        self.assertEqual(subscriber.own_reviews_response.reviews, (
            {"id": 9, "text": "Отзыв", "rating": 5, "moderation_status": "New", "book_description_id": 42},
        ))
        storage.get_review.assert_called_once_with(9)

    def test_own_reviews_json_keeps_order_and_only_public_fields(self):
        reviews = [
            Review(13, "Первый", 2, 17, ModerationStatus.DECLINED, book_description_id=8),
            Review(11, "Второй", 5, 17, ModerationStatus.ACCEPTED, book_description_id=7),
        ]
        subscriber = ApplicationSubscriber()
        subscriber.on_own_reviews_found(reviews)
        self.assertEqual(json.loads(subscriber.own_reviews_response.to_json()), {"reviews": [
            {"id": 13, "text": "Первый", "rating": 2, "moderation_status": "Declined", "book_description_id": 8},
            {"id": 11, "text": "Второй", "rating": 5, "moderation_status": "Accepted", "book_description_id": 7},
        ]})

    def test_own_review_without_book_reference_has_null_book_id(self):
        subscriber = ApplicationSubscriber()
        subscriber.on_own_reviews_found([Review(9, "Черновик", 3, 17, ModerationStatus.NEW)])
        self.assertEqual(subscriber.own_reviews_response.reviews, ({
            "id": 9, "text": "Черновик", "rating": 3,
            "moderation_status": "New", "book_description_id": None,
        },))

    def test_own_reviews_reject_missing_moderation_status(self):
        with self.assertRaises(ValueError):
            ApplicationSubscriber().on_own_reviews_found([Review(9, "Отзыв", 5, 17)])
