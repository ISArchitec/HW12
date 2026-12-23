import json
import unittest

from book import BookDescription
from web_service.application_subscriber import ApplicationSubscriber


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
