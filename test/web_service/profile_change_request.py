import json
import unittest

from web_service.profile_change_request import ProfileChangeRequest


class ProfileChangeRequestTest(unittest.TestCase):
    def test_preserves_unicode_and_spaces_for_both_changes(self):
        for field in ("new_name", "new_password"):
            with self.subTest(field=field):
                data = {"current_password": " old ", field: " Лея "}
                request = ProfileChangeRequest.from_json(json.dumps(data, ensure_ascii=False).encode(), field)
                self.assertEqual(request.current_password, " old ")
                self.assertEqual(request.new_value, " Лея ")

    def test_passwords_are_hidden_in_repr(self):
        request = ProfileChangeRequest.from_json(
            b'{"current_password":"secret1","new_password":"secret2"}', "new_password"
        )
        self.assertNotIn("secret1", repr(request))
        self.assertNotIn("secret2", repr(request))

    def test_rejects_invalid_json_and_non_objects(self):
        for body in (b"", b"{", b"\xff", b"null", b"[]", b"0", b"[" * 2000 + b"]" * 2000):
            with self.subTest(body=body), self.assertRaises(ValueError):
                ProfileChangeRequest.from_json(body, "new_name")

    def test_requires_exact_fields_for_requested_change(self):
        for data in (
            {"current_password": "old"},
            {"new_name": "Leia"},
            {"current_password": "old", "new_password": "new"},
            {"current_password": "old", "new_name": "Leia", "name": "Han"},
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                ProfileChangeRequest.from_json(json.dumps(data).encode(), "new_name")

    def test_rejects_non_string_values(self):
        for key in ("current_password", "new_password"):
            for value in (None, 42, False, [], {}):
                data = {"current_password": "old", "new_password": "new"}
                data[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    ProfileChangeRequest.from_json(json.dumps(data).encode(), "new_password")
