import json
import os
from unittest.mock import patch

from support.sqlite_support_request_storage import SQLiteSupportRequestStorage
from test.integration.api_test_case import ApiTestCase, origin


class SupportRequestsTest(ApiTestCase):
    def sign_in(self, name="Лея"):
        status, headers, _ = self.post({"name": name, "password": "old"}, path="/login")
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def submit(self, cookie, payload):
        return self.request(
            "POST", "/profile/support-requests", json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            Cookie=cookie, **{"Content-Type": "application/json"},
        )

    def requests(self, cookie):
        return self.request("GET", "/profile/support-requests", Cookie=cookie)

    def test_create_and_read_keep_order_nullable_answers_and_unicode_after_restart(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        self.assertEqual(self.requests(cookie)[2], {"support_requests": []})
        self.assertEqual(self.submit(cookie, {"text": "  Ёжик\nнужна помощь  "})[0], 201)
        self.assertEqual(self.submit(cookie, {"text": "Второй вопрос"})[0], 201)
        status, headers, body = self.requests(cookie)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "application/json")
        self.assertEqual(body, {"support_requests": [
            {"id": 1, "text": "Ёжик\nнужна помощь", "answer": None},
            {"id": 2, "text": "Второй вопрос", "answer": None},
        ]})
        self.stop_api(self.api)
        self.start_api()
        self.assertEqual(self.requests(self.sign_in())[2], body)

    def test_saved_unicode_answer_is_visible_after_server_restart(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.assertEqual(self.submit(cookie, {"text": "Когда доставят книгу?"})[0], 201)
        request_id = self.requests(cookie)[2]["support_requests"][0]["id"]
        with patch.dict(os.environ, {"DB_PATH": str(self.database)}):
            storage = SQLiteSupportRequestStorage()
            request = storage.get_support_request(request_id)
            request.set_answer("Приедет завтра, Ёжик!")
            storage.save(request)
        self.stop_api(self.api)
        self.start_api()
        self.assertEqual(self.requests(self.sign_in())[2], {"support_requests": [
            {"id": request_id, "text": "Когда доставят книгу?", "answer": "Приедет завтра, Ёжик!"},
        ]})

    def test_each_user_sees_only_own_support_requests(self):
        self.register("Лея", "old")
        self.register("Хан", "old")
        first = self.sign_in()
        second = self.sign_in("Хан")
        self.assertEqual(self.submit(first, {"text": "Вопрос Леи"})[0], 201)
        self.assertEqual(self.requests(second)[2], {"support_requests": []})
        self.assertEqual(self.submit(second, {"text": "Вопрос Хана"})[0], 201)
        self.assertEqual([item["text"] for item in self.requests(first)[2]["support_requests"]], ["Вопрос Леи"])
        self.assertEqual([item["text"] for item in self.requests(second)[2]["support_requests"]], ["Вопрос Хана"])

    def test_missing_and_invalid_sessions_cannot_read_or_create_requests(self):
        self.register("Лея", "old")
        owner = self.sign_in()
        body = json.dumps({"text": "Вопрос"}).encode()
        for invalid in (None, "session=invalid"):
            with self.subTest(cookie=invalid):
                headers = {"Cookie": invalid} if invalid is not None else {}
                self.assertEqual(self.request("GET", "/profile/support-requests", **headers)[0], 401)
                self.assertEqual(self.request(
                    "POST", "/profile/support-requests", body, **headers,
                    **{"Content-Type": "application/json"},
                )[0], 401)
        self.assertEqual(self.requests(owner)[2], {"support_requests": []})

    def test_invalid_json_and_client_supplied_owner_do_not_create_requests(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        for body in (
            b"{", b"\xff", b"[]", b"null", b"{}",
            json.dumps({"text": ""}).encode(),
            json.dumps({"text": " \t "}).encode(),
            json.dumps({"text": "\u2003"}).encode(),
            json.dumps({"text": 1}).encode(),
            json.dumps({"text": "Вопрос", "user_id": 42}).encode(),
            json.dumps({"text": "Вопрос", "action": "create"}).encode(),
        ):
            with self.subTest(body=body[:40]):
                self.assertEqual(self.request(
                    "POST", "/profile/support-requests", body,
                    Cookie=cookie, **{"Content-Type": "application/json"},
                )[0], 400)
        self.assertEqual(self.requests(cookie)[2], {"support_requests": []})

    def test_origin_content_type_size_query_and_preflight_are_enforced(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        body = json.dumps({"text": "Вопрос"}).encode()
        self.assertEqual(self.request(
            "POST", "/profile/support-requests", body, Cookie=cookie,
            Origin="http://foreign.invalid", **{"Content-Type": "application/json"},
        )[0], 403)
        self.assertEqual(self.request(
            "POST", "/profile/support-requests", body, Cookie=cookie,
            **{"Content-Type": "text/plain"},
        )[0], 415)
        self.assertEqual(self.request(
            "POST", "/profile/support-requests", body.ljust(16 * 1024 + 1), Cookie=cookie,
            **{"Content-Type": "application/json"},
        )[0], 413)
        self.assertEqual(self.request("GET", "/profile/support-requests?user_id=1", Cookie=cookie)[0], 400)
        status, headers, _ = self.request("OPTIONS", "/profile/support-requests")
        self.assertEqual(status, 204)
        self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
        self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")
        self.assertIn("POST", headers["Access-Control-Allow-Methods"])
        self.assertEqual(self.requests(cookie)[2], {"support_requests": []})

    def test_unavailable_database_returns_service_unavailable(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.database.rename(self.database.with_suffix(".offline"))
        self.database.mkdir()
        self.assertEqual(self.requests(cookie)[0], 503)
        self.assertEqual(self.submit(cookie, {"text": "Вопрос"})[0], 503)
