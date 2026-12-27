import json
import unittest

from web_service.wish_lists_response import WishListsResponse


class WishListsResponseTest(unittest.TestCase):
    def test_empty_wish_lists_are_an_empty_json_array(self):
        self.assertEqual(json.loads(WishListsResponse(()).to_json()), {"wish_lists": []})

    def test_serializes_exact_unicode_names_ordered_books_and_null_fields(self):
        wish_lists = (
            {"name": " Позже ", "books": (
                {"id": 7, "title": "Ёжик", "author": None, "category": "Сказка", "cover_file_name": None},
                {"id": 3, "title": "Мир", "author": "Автор", "category": None, "cover_file_name": "cover.svg"},
            )},
            {"name": "Читаю", "books": ()},
        )
        self.assertEqual(json.loads(WishListsResponse(wish_lists).to_json()), {"wish_lists": [
            {"name": " Позже ", "books": [
                {"id": 7, "title": "Ёжик", "author": None, "category": "Сказка", "cover_file_name": None},
                {"id": 3, "title": "Мир", "author": "Автор", "category": None, "cover_file_name": "cover.svg"},
            ]},
            {"name": "Читаю", "books": []},
        ]})

    def test_cyrillic_names_are_encoded_as_utf8_bytes(self):
        response = WishListsResponse(({"name": "Ёжик", "books": ()},))
        self.assertIn("Ёжик".encode("utf-8"), response.to_json())
