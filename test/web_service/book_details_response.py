import json
import unittest

from web_service.book_details_response import BookDetailsResponse


class BookDetailsResponseTest(unittest.TestCase):
    def test_details_preserve_cover_file_name_and_price_or_null(self):
        for price in ("799.90", None):
            with self.subTest(price=price):
                response = BookDetailsResponse(7, "Мир", "Автор", "Роман", "cover.png", price, price is not None, ())
                self.assertEqual(json.loads(response.to_json()), {
                    "id": 7, "title": "Мир", "author": "Автор", "category": "Роман",
                    "cover_file_name": "cover.png", "price": price, "has_offer": price is not None, "reviews": [],
                })
