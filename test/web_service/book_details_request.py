import json
import unittest

from web_service.book_details_request import BookDetailsRequest


class BookDetailsRequestTest(unittest.TestCase):
    def test_accepts_integer_id_boundaries(self):
        for value in (1, 2**63 - 1):
            with self.subTest(value=value):
                request = BookDetailsRequest.from_json(json.dumps({"id": value}).encode())
                self.assertEqual(request.id, value)

    def test_rejects_non_integer_and_out_of_range_ids(self):
        for value in (None, True, 1.0, "1", [], {}, -1, 0, 2**63):
            with self.subTest(value=value), self.assertRaises(ValueError):
                BookDetailsRequest.from_json(json.dumps({"id": value}).encode())

    def test_requires_exactly_one_id_field(self):
        for body in (b"{", b"[]", b"{}", b'{"id":1,"price":0}'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                BookDetailsRequest.from_json(body)
