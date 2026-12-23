import json
import unittest

from web_service.health_response import HealthResponse


class HealthResponseTest(unittest.TestCase):
    def test_health_json_uses_the_status_field(self):
        body = HealthResponse("ok").to_json()
        self.assertEqual(json.loads(body.decode()), {"status": "ok"})
