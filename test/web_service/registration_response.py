import json
import unittest

from web_service.registration_response import RegistrationResponse


class RegistrationResponseTest(unittest.TestCase):
    def test_success_json_contains_only_the_message(self):
        body = RegistrationResponse("Учётная запись создана.").to_json()
        self.assertEqual(json.loads(body.decode()), {"message": "Учётная запись создана."})
