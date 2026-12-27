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

    def test_search_rounds_accepted_ratings_without_loading_text(self):
        storage = Mock(spec=IReviewStorage)
        reviews = [
            Review(i, rating=rating, moderation_status=ModerationStatus.ACCEPTED, storage=storage)
            for i, rating in enumerate((4, 5, 5), start=1)
        ]
        reviews.append(Review(4, "Скрытый", 1, None, ModerationStatus.NEW))
        subscriber = ApplicationSubscriber()
        subscriber.on_books_found([BookDescription(7, 42, reviews=reviews)])
        self.assertEqual(subscriber.book_search_response.books[0]["rating"], 4.7)
        storage.get_review.assert_not_called()

    def test_details_show_only_complete_accepted_reviews_without_author_id(self):
        reviews = [
            Review(1, "Текст", 5, 42, ModerationStatus.ACCEPTED),
            Review(2, "Скрытый", 1, 42, ModerationStatus.NEW),
            Review(3, "Отклонён", 2, 42, ModerationStatus.DECLINED),
            Review(4, "  ", 3, 42, ModerationStatus.ACCEPTED),
            Review(5, "Без оценки", None, 42, ModerationStatus.ACCEPTED),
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
