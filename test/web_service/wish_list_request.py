import json
import unittest

from web_service.wish_list_request import WishListRequest


class WishListRequestTest(unittest.TestCase):
    def test_create_and_delete_keep_exact_unicode_name(self):
        for action in ("create", "delete"):
            with self.subTest(action=action):
                body = json.dumps({"action": action, "name": " Ёжик "}).encode("utf-8")
                self.assertEqual(WishListRequest.from_json(body), WishListRequest(action, " Ёжик "))

    def test_add_and_remove_accept_book_id_boundaries(self):
        for action in ("add", "remove_book"):
            for book_id in (1, 2**63 - 1):
                with self.subTest(action=action, book_id=book_id):
                    body = json.dumps({"action": action, "name": "Позже", "book_id": book_id}).encode()
                    self.assertEqual(WishListRequest.from_json(body), WishListRequest(action, "Позже", book_id))

    def test_rejects_malformed_non_object_and_deep_json(self):
        for body in (b"", b"{", b"\xff", b"[]", b"null", b"1", ("[" * 1100 + "]" * 1100).encode()):
            with self.subTest(body=body[:20]), self.assertRaises(ValueError):
                WishListRequest.from_json(body)

    def test_rejects_unknown_action_and_wrong_keys(self):
        for data in (
            {}, {"action": "list", "name": "Позже"}, {"action": "create"},
            {"action": "create", "name": "Позже", "book_id": 1},
            {"action": "create", "name": "Позже", "user_id": 42},
            {"action": "add", "name": "Позже"},
            {"action": "add", "name": "Позже", "book_id": 1, "extra": 1},
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                WishListRequest.from_json(json.dumps(data).encode())

    def test_rejects_blank_and_non_string_names(self):
        for name in ("", " \t ", None, 1, False, [], {}):
            with self.subTest(name=name), self.assertRaises(ValueError):
                WishListRequest.from_json(json.dumps({"action": "create", "name": name}).encode())

    def test_rejects_non_integer_or_out_of_range_book_ids(self):
        for book_id in (0, -1, 2**63, True, 1.0, "1", None, [], {}):
            with self.subTest(book_id=book_id), self.assertRaises(ValueError):
                WishListRequest.from_json(json.dumps({
                    "action": "add", "name": "Позже", "book_id": book_id,
                }).encode())
