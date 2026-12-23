import json
import unittest

from web_service.book_search_request import BookSearchRequest


class BookSearchRequestTest(unittest.TestCase):
    def test_accepts_unicode_query(self):
        request = BookSearchRequest.from_json('{"name":"Война и мир"}'.encode())
        self.assertEqual(request.name, "Война и мир")

    def test_rejects_malformed_json_and_invalid_fields(self):
        for body in (b"{", b"\xff", b"[]", b"null", b"{}", b'{"name":"a","extra":1}'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                BookSearchRequest.from_json(body)

    def test_rejects_non_string_queries(self):
        for value in (None, 42, False, [], {}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                BookSearchRequest.from_json(json.dumps({"name": value}).encode())
