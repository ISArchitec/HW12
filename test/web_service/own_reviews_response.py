import json
import unittest

from web_service.own_reviews_response import OwnReviewsResponse


class OwnReviewsResponseTest(unittest.TestCase):
    def test_empty_history_is_an_empty_array(self):
        self.assertEqual(json.loads(OwnReviewsResponse(()).to_json()), {"reviews": []})

    def test_serializes_text_rating_and_moderation_status_in_order(self):
        reviews = (
            {"id": 9, "text": "Полный\nотзыв", "rating": 5, "moderation_status": "New"},
            {"id": 3, "text": "Второй", "rating": 1, "moderation_status": "Declined"},
        )
        self.assertEqual(json.loads(OwnReviewsResponse(reviews).to_json()), {"reviews": list(reviews)})
