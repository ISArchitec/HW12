import json
import unittest

from web_service.support_request_request import SupportRequestRequest


class SupportRequestRequestTest(unittest.TestCase):
    def test_keeps_unicode_text_and_surrounding_spaces(self):
        text = "  Ёжик\nнужна помощь  "
        body = json.dumps({"text": text}, ensure_ascii=False).encode("utf-8")
        self.assertEqual(SupportRequestRequest.from_json(body).text, text)

    def test_rejects_malformed_non_object_and_deep_json(self):
        for body in (b"", b"{", b"[]", b"null", b"1", ("[" * 1100 + "]" * 1100).encode()):
            with self.subTest(body=body[:20]), self.assertRaises(ValueError):
                SupportRequestRequest.from_json(body)

    def test_rejects_missing_extra_and_client_identity_fields(self):
        for data in (
            {}, {"message": "Вопрос"}, {"text": "Вопрос", "user_id": 42},
            {"text": "Вопрос", "action": "create"},
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                SupportRequestRequest.from_json(json.dumps(data).encode())

    def test_rejects_blank_and_non_string_text(self):
        for text in ("", " \t ", "\u2003", None, 1, True, [], {}):
            with self.subTest(text=text), self.assertRaises(ValueError):
                SupportRequestRequest.from_json(json.dumps({"text": text}).encode())

    def test_invalid_utf8_raises_unicode_error(self):
        with self.assertRaises(UnicodeError):
            SupportRequestRequest.from_json(b'{"text":"\xff"}')
