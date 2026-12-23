import hashlib
import sqlite3
from contextlib import closing
from http.cookies import SimpleCookie

from test.integration.api_test_case import ApiTestCase, origin


class LoginTest(ApiTestCase):
    def login(self, name, password):
        return self.post({"name": name, "password": password}, path="/login")

    def test_login_sets_cookie_and_restores_session_without_changing_user(self):
        self.assertEqual(self.register("Лея", "  secret  ")[0], 201)
        users = self.users()
        status, headers, body = self.login(" Лея ", "  secret  ")
        self.assertEqual((status, body), (200, {"name": "Лея"}))
        self.assertEqual(headers.get_content_type(), "application/json")
        self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
        self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")
        cookie, = SimpleCookie(headers["Set-Cookie"]).values()
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"].lower(), "lax")
        self.assertEqual(cookie["path"], "/")
        status, headers, body = self.request("GET", "/session", Cookie=cookie.OutputString(attrs=[]))
        self.assertEqual((status, body), (200, {"name": "Лея"}))
        self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")
        self.assertEqual(self.users(), users)

    def test_login_accepts_existing_scrypt_records_without_rewriting_them(self):
        salt = bytes(range(16))
        digest = hashlib.scrypt(
            b"existing", salt=salt, n=32768, r=8, p=3, maxmem=64 * 1024**2
        )
        stored = f"scrypt$32768$8$3${salt.hex()}${digest.hex()}"
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO users (name, password_hash) VALUES (?, ?)", ("Лея", stored))
        self.assertEqual(self.login("Лея", "existing")[0], 200)
        self.assertEqual(self.users(), [("Лея", stored)])

    def test_login_denies_wrong_password_and_unknown_user_identically(self):
        self.assertEqual(self.register("Лея", "  secret  ")[0], 201)
        users = self.users()
        failures = []
        for name in ("Лея", "Хан"):
            status, headers, body = self.login(name, "secret")
            self.assertEqual(status, 401)
            self.assertTrue(body["error"])
            self.assertNotIn("Set-Cookie", headers)
            failures.append(body)
        self.assertEqual(failures[0], failures[1])
        self.assertEqual(self.users(), users)

    def test_invalid_login_requests_are_rejected(self):
        for payload in (b"{", {}, {"name": "a"}, {"password": "b"}):
            with self.subTest(payload=payload):
                self.assertEqual(self.post(payload, path="/login")[0], 400)
        for value in ("", " \t ", None, 1, [], {}, "\ud800"):
            with self.subTest(value=value):
                self.assertEqual(self.login(value, "secret")[0], 400)
                self.assertEqual(self.login("Лея", value)[0], 400)
        self.assertEqual(self.users(), [])

    def test_session_requires_a_valid_cookie(self):
        self.assertEqual(self.register("Лея")[0], 201)
        status, headers, _ = self.login("Лея", "book secret")
        self.assertEqual(status, 200)
        cookie, = SimpleCookie(headers["Set-Cookie"]).values()
        for options in ({}, {"Cookie": f"{cookie.key}=invalid"}):
            status, _, body = self.request("GET", "/session", **options)
            self.assertEqual(status, 401)
            self.assertTrue(body["error"])

    def test_restart_discards_session_but_preserves_credentials(self):
        self.assertEqual(self.register("Лея")[0], 201)
        status, headers, _ = self.login("Лея", "book secret")
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"].split(";", 1)[0]
        self.stop_api(self.api)
        self.start_api()
        self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 401)
        self.assertEqual(self.login("Лея", "book secret")[0], 200)

    def test_login_with_unavailable_database_returns_service_error(self):
        self.database.rename(self.database.with_suffix(".offline"))
        self.database.mkdir()
        status, headers, body = self.login("Лея", "secret")
        self.assertEqual(status, 503)
        self.assertTrue(body["error"])
        self.assertNotIn("Set-Cookie", headers)

    def test_login_accepts_credentialed_json_preflight(self):
        status, headers, _ = self.request("OPTIONS", "/login", **{
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        self.assertIn(status, (200, 204))
        self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
        self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")
        self.assertIn("POST", headers["Access-Control-Allow-Methods"])
        self.assertIn("content-type", headers["Access-Control-Allow-Headers"].lower())
