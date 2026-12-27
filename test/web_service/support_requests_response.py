import json
import unittest

from web_service.support_requests_response import SupportRequestsResponse


class SupportRequestsResponseTest(unittest.TestCase):
    def test_empty_history_is_an_empty_json_array(self):
        self.assertEqual(json.loads(SupportRequestsResponse(()).to_json()), {"support_requests": []})

    def test_serializes_ordered_requests_and_nullable_answer_without_author_id(self):
        requests = (
            {"id": 9, "text": "Первый\nвопрос", "answer": None},
            {"id": 3, "text": "Второй вопрос", "answer": "Ответ"},
        )
        self.assertEqual(json.loads(SupportRequestsResponse(requests).to_json()), {
            "support_requests": list(requests),
        })

    def test_cyrillic_text_and_answer_are_utf8_bytes(self):
        response = SupportRequestsResponse(({"id": 9, "text": "Ёжик", "answer": "Поможем"},))
        self.assertIn("Ёжик".encode("utf-8"), response.to_json())
        self.assertIn("Поможем".encode("utf-8"), response.to_json())
