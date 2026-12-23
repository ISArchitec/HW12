import json
import unittest

from web_service.session_response import SessionResponse


class SessionResponseTest(unittest.TestCase):
    def test_session_json_contains_only_the_name(self):
        body = SessionResponse("Лея").to_json()
        self.assertEqual(json.loads(body), {"name": "Лея"})
