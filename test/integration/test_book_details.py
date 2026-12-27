import json
import unittest
from decimal import Decimal
from unittest.mock import Mock

from application.open_book_scenario import OpenBookScenario
from book import BookDescription, IBookStorage
from order import IOfferStorage, Offer
from test.integration.api_test_case import ApiTestCase
from web_service.application_subscriber import ApplicationSubscriber
from web_service.book_details_response import BookDetailsResponse


class BookDetailsTest(ApiTestCase):
    def sign_in(self):
        self.register("Лея", "old")
        status, headers, _ = self.post({"name": "Лея", "password": "old"}, path="/login")
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def details(self, cookie, payload):
        return self.request(
            "POST", "/books/details", json.dumps(payload).encode(),
            Cookie=cookie, **{"Content-Type": "application/json"},
        )

    def test_details_require_active_session(self):
        self.assertEqual(self.post({"id": 1}, path="/books/details")[0], 401)
        self.assertEqual(self.details("session=invalid", {"id": 1})[0], 401)

    def test_invalid_requests_and_missing_books_have_distinct_statuses(self):
        cookie = self.sign_in()
        for payload in ({}, {"id": 0}, {"id": True}, {"id": "1"}, {"id": 2**63}, {"id": 1, "extra": 0}):
            with self.subTest(payload=payload):
                self.assertEqual(self.details(cookie, payload)[0], 400)
        self.assertEqual(self.details(cookie, {"id": 2**63 - 1})[0], 404)

    def test_details_include_only_public_fields_and_current_price_when_available(self):
        cookie = self.sign_in()
        for book_id, title, cover, price in (
            (1, "Война и мир", "war-and-peace.svg", "799.90"),
            (2, "Анна Каренина", "anna-karenina.svg", None),
        ):
            with self.subTest(book_id=book_id):
                status, _, body = self.details(cookie, {"id": book_id})
                self.assertEqual(status, 200)
                reviews = body.pop("reviews")
                self.assertCountEqual([review["rating"] for review in reviews], [4, 5] if book_id == 1 else [])
                for review in reviews:
                    self.assertEqual(set(review), {"id", "text", "rating"})
                    self.assertTrue(review["text"].strip())
                self.assertEqual(body, {
                    "id": book_id, "title": title, "author": "Лев Толстой", "category": "Роман",
                    "cover_file_name": cover, "price": price, "has_offer": price is not None,
                })


class OpenBookSubscriberTest(unittest.TestCase):
    def test_details_with_lazy_offer_reference_load_book_only_once(self):
        books = Mock(spec=IBookStorage)
        books.get_book_description.return_value = BookDescription(
            7, 42, "Мир", "Автор", "Роман", "cover.png", actual_offer_id=17
        )
        offers = Mock(spec=IOfferStorage)
        offers.get_offer.return_value = Offer(17, BookDescription(7, storage=books), Decimal("19.90"), True)
        subscriber = ApplicationSubscriber()
        OpenBookScenario(books, offers, ["7"], subscriber).run()
        expected = BookDetailsResponse(7, "Мир", "Автор", "Роман", "cover.png", "19.90", True, ())
        self.assertEqual(subscriber.book_details_response, expected)
        books.get_book_description.assert_called_once_with(7)
