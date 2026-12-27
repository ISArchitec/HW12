import json
import unittest

from web_service.review_request import ReviewRequest


class ReviewRequestTest(unittest.TestCase):
    def test_trims_text_and_accepts_id_and_rating_boundaries(self):
        for book_id, rating in ((1, 1), (2**63 - 1, 5)):
            with self.subTest(book_id=book_id, rating=rating):
                data = {"id": book_id, "text": " Отзыв\nо книге ", "rating": rating}
                request = ReviewRequest.from_json(json.dumps(data).encode())
                self.assertEqual((request.id, request.text, request.rating), (book_id, "Отзыв\nо книге", rating))

    def test_rejects_invalid_fields(self):
        for key, values in (
            ("id", [0, -1, 2**63, True, 1.0, "1"]),
            ("rating", [0, 6, True, 2.5, "5", None]),
            ("text", ["", "\u2003", None, 1, []]),
        ):
            for value in values:
                data = {"id": 1, "text": "Текст", "rating": 5}
                data[key] = value
                with self.subTest(data=data), self.assertRaises(ValueError):
                    ReviewRequest.from_json(json.dumps(data).encode())

    def test_rejects_invalid_json_missing_and_extra_keys(self):
        for body in (b"{", b"[]", b'{"id":1,"rating":4}', b'{"id":1,"text":"ok","rating":4,"user_id":2}'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                ReviewRequest.from_json(body)
