import json
import unittest

from web_service.registration_request import RegistrationRequest


class RegistrationRequestTest(unittest.TestCase):
    def test_json_preserves_unicode_and_spaces(self):
        request = RegistrationRequest.from_json('{"name":" Лея ","password":" secret "}'.encode())
        self.assertEqual(request.name, " Лея ")
        self.assertEqual(request.password, " secret ")

    def test_rejects_invalid_json_and_non_objects(self):
        for body in (b"", b"{", b"\xff", b"null", b"[]", b"0"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                RegistrationRequest.from_json(body)

    def test_requires_string_name_and_password(self):
        for key in ("name", "password"):
            data = {"name": "Лея", "password": "secret"}
            del data[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                RegistrationRequest.from_json(json.dumps(data).encode())
            for value in (None, 42, False, [], {}):
                data[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    RegistrationRequest.from_json(json.dumps(data).encode())
