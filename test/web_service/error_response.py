import json
import unittest

from web_service.error_response import ErrorResponse


class ErrorResponseTest(unittest.TestCase):
    def test_error_json_preserves_quoted_text(self):
        message = 'Имя "Лея" занято.'
        body = ErrorResponse(message).to_json()
        self.assertEqual(json.loads(body.decode()), {"error": message})
