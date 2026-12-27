import json
import unittest

from web_service.book_search_response import BookSearchResponse


class BookSearchResponseTest(unittest.TestCase):
    def test_serializes_books_with_nullable_fields(self):
        book = {"id": 7, "title": "Война и мир", "author": None, "category": None,
                "cover_file_name": None, "rating": None}
        body = BookSearchResponse((book,)).to_json()
        self.assertEqual(json.loads(body), {"books": [book]})

    def test_no_matches_serializes_as_empty_array(self):
        self.assertEqual(json.loads(BookSearchResponse(()).to_json()), {"books": []})
