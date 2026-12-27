import json
import os
from unittest.mock import patch

from book import BookDescription
from book.sqlite_book_storage import SQLiteBookStorage
from test.integration.api_test_case import ApiTestCase


class BookSearchTest(ApiTestCase):
    def sign_in(self):
        status, headers, _ = self.post({"name": "Лея", "password": "old"}, path="/login")
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def search(self, cookie, payload):
        return self.request(
            "POST", "/books/search", json.dumps(payload).encode(),
            Cookie=cookie, **{"Content-Type": "application/json"},
        )

    def test_search_requires_active_session(self):
        self.assertEqual(self.post({"name": "мир"}, path="/books/search")[0], 401)
        self.assertEqual(self.search("session=invalid", {"name": "мир"})[0], 401)

    def test_search_rejects_invalid_queries(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        for payload in ({}, {"name": ""}, {"name": "  "}, {"name": 1}, {"name": "мир", "id": 1}):
            with self.subTest(payload=payload):
                status, _, body = self.search(cookie, payload)
                self.assertEqual(status, 400)
                self.assertTrue(body["error"])

    def test_search_matches_title_author_and_category_fragments_ignoring_case(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        war = {"id": 1, "title": "Война и мир", "author": "Лев Толстой", "category": "Роман",
               "cover_file_name": "war-and-peace.svg", "rating": 4.5}
        anna = {"id": 2, "title": "Анна Каренина", "author": "Лев Толстой", "category": "Роман",
                "cover_file_name": "anna-karenina.svg", "rating": None}
        for query, matches in (("  ЙнА И  ", [war]), ("оЛсТ", [war, anna]), ("несуществующая", [])):
            with self.subTest(query=query):
                status, _, body = self.search(cookie, {"name": query})
                self.assertEqual((status, body), (200, {"books": matches}))
        status, _, body = self.search(cookie, {"name": "оМаН"})
        self.assertEqual(status, 200)
        self.assertIn(war, body["books"])
        self.assertIn(anna, body["books"])

    def test_restart_preserves_saved_books_and_search_treats_wildcards_literally(self):
        self.register("Лея", "old")
        self.stop_api(self.api)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            storage = SQLiteBookStorage()
            storage.save(BookDescription(7, 42, "Straße%_"))
            storage.save(BookDescription(8, 42, "StrasseXYZ"))
        self.start_api()
        cookie = self.sign_in()
        expected = {"id": 7, "title": "Straße%_", "author": None, "category": None,
                    "cover_file_name": None, "rating": None}
        for query in ("STRASSE%", "_"):
            with self.subTest(query=query):
                status, _, body = self.search(cookie, {"name": query})
                self.assertEqual((status, body), (200, {"books": [expected]}))
        self.assertEqual(len(self.search(cookie, {"name": "Толстой"})[2]["books"]), 2)

    def test_title_match_precedes_author_and_category_matches_with_lower_ids(self):
        self.register("Лея", "old")
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            storage = SQLiteBookStorage()
            storage.save(BookDescription(7, 42, author="Луна"))
            storage.save(BookDescription(8, 42, category="Луна"))
            storage.save(BookDescription(9, 42, title="Луна"))
        status, _, body = self.search(self.sign_in(), {"name": "луна"})
        self.assertEqual(status, 200)
        self.assertEqual([book["id"] for book in body["books"]], [9, 7, 8])
