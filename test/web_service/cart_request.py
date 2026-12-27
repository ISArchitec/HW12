import json
import unittest
from dataclasses import FrozenInstanceError

from web_service.cart_request import CartRequest


class CartRequestTest(unittest.TestCase):
    def test_accepts_integer_boundaries_in_either_key_order(self):
        for data in (
            {"book_id": 1, "quantity": 2},
            {"quantity": 2**63 - 1, "book_id": 2**63 - 1},
        ):
            with self.subTest(data=data):
                request = CartRequest.from_json(json.dumps(data).encode())
                self.assertEqual(request, CartRequest(data["book_id"], data["quantity"]))

    def test_request_fields_are_read_only(self):
        request = CartRequest.from_json(b'{"book_id":1,"quantity":2}')
        with self.assertRaises(FrozenInstanceError):
            request.quantity = 3

    def test_rejects_malformed_and_non_object_json(self):
        for body in (b"", b"{", b"\xff", b"[]", b"null", b"1", ("[" * 1100 + "]" * 1100).encode()):
            with self.subTest(body=body[:20]), self.assertRaises(ValueError):
                CartRequest.from_json(body)

    def test_rejects_missing_and_extra_keys(self):
        for data in ({}, {"book_id": 1}, {"quantity": 2},
                     {"book_id": 1, "quantity": 2, "user_id": 42}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                CartRequest.from_json(json.dumps(data).encode())

    def test_rejects_invalid_book_ids(self):
        for book_id in (0, -1, 2**63, True, 1.0, "1", None, [], {}):
            with self.subTest(book_id=book_id), self.assertRaises(ValueError):
                CartRequest.from_json(json.dumps({"book_id": book_id, "quantity": 2}).encode())

    def test_rejects_invalid_quantities(self):
        for quantity in (0, -1, 2**63, True, 1.0, "2", None, [], {}):
            with self.subTest(quantity=quantity), self.assertRaises(ValueError):
                CartRequest.from_json(json.dumps({"book_id": 1, "quantity": quantity}).encode())
