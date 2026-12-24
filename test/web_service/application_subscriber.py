import json
import unittest
from decimal import Decimal

from book import BookDescription
from order import Offer
from web_service.application_subscriber import ApplicationSubscriber
from web_service.book_details_response import BookDetailsResponse


class ApplicationSubscriberTest(unittest.TestCase):
    def test_response_contains_only_search_fields(self):
        subscriber = ApplicationSubscriber()
        book = BookDescription(7, 42, "Мир", "Автор", "Роман", "cover.png", 9, 17)
        subscriber.on_books_found(iter([book]))
        expected = {"id": 7, "title": "Мир", "author": "Автор", "category": "Роман"}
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
        expected = BookDetailsResponse(7, "Мир", "Автор", "Роман", "cover.png", None)
        self.assertEqual(subscriber.book_details_response, expected)

    def test_opening_offer_returns_book_details_with_fixed_point_price_or_none(self):
        subscriber = ApplicationSubscriber()
        book = BookDescription(7, 42, "Мир", "Автор", "Роман", "cover.png", actual_offer_id=17)
        for price, text in ((Decimal("19.90"), "19.90"), (Decimal("1E+3"), "1000"), (None, None)):
            with self.subTest(price=price):
                subscriber.on_book_opened(Offer(17, book, price, True))
                expected = BookDetailsResponse(7, "Мир", "Автор", "Роман", "cover.png", text)
                self.assertEqual(subscriber.book_details_response, expected)
