from http.cookies import SimpleCookie
from unittest.mock import patch

from test.integration.handler_test_case import HandlerTestCase


class SessionTest(HandlerTestCase):
    def login(self, **headers):
        return self.request("POST", "/login", b'{"name":"Leia","password":"example"}', **headers)

    def start_session(self, **headers):
        status, response_headers, _ = self.login(**headers)
        self.assertEqual(status, 200)
        return SimpleCookie(response_headers["Set-Cookie"])["session"]

    @patch("web_service._sessions.monotonic")
    def test_session_expires_exactly_after_one_hour(self, clock):
        clock.return_value = 100
        session = self.start_session()
        self.assertEqual(session["max-age"], "3600")
        cookie = session.OutputString(attrs=[])
        clock.return_value = 3699
        self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 200)
        clock.return_value = 3700
        self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 401)

    def test_second_login_replaces_old_session_cookie(self):
        previous = self.start_session().OutputString(attrs=[])
        current = self.start_session(Cookie=previous).OutputString(attrs=[])
        self.assertNotEqual(previous, current)
        self.assertEqual(self.request("GET", "/session", Cookie=previous)[0], 401)
        self.assertEqual(self.request("GET", "/session", Cookie=current)[0], 200)

    def test_untrusted_origin_cannot_start_session(self):
        status, headers, body = self.login(Origin="https://other.example")
        self.assertEqual(status, 403)
        self.assertTrue(body["error"])
        self.assertNotIn("Set-Cookie", headers)
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        self.factory.create.assert_not_called()

    def test_session_returns_503_when_user_lookup_fails(self):
        cookie = self.start_session().OutputString(attrs=[])
        self.load_user_name.side_effect = OSError
        status, _, body = self.request("GET", "/session", Cookie=cookie)
        self.assertEqual(status, 503)
        self.assertTrue(body["error"])

    def test_session_returns_401_when_user_no_longer_exists(self):
        cookie = self.start_session().OutputString(attrs=[])
        self.load_user_name.return_value = None
        status, _, body = self.request("GET", "/session", Cookie=cookie)
        self.assertEqual(status, 401)
        self.assertTrue(body["error"])
        self.load_user_name.assert_called_with(17)

    def test_password_commit_failure_keeps_both_sessions_without_new_cookie(self):
        first = self.start_session().OutputString(attrs=[])
        second = self.start_session().OutputString(attrs=[])
        self.commit.reset_mock()
        self.commit.side_effect = OSError
        status, headers, body = self.request(
            "POST", "/profile/password",
            b'{"current_password":"example","new_password":"updated"}', Cookie=first,
        )
        self.commit.assert_called_once_with()
        self.assertEqual(status, 503)
        self.assertTrue(body["error"])
        self.assertNotIn("Set-Cookie", headers)
        self.commit.side_effect = None
        for cookie in (first, second):
            status, _, body = self.request("GET", "/session", Cookie=cookie)
            self.assertEqual((status, body), (200, {"name": "Leia"}))

    def test_logout_clears_only_current_session_and_can_be_repeated_without_cookie(self):
        current = self.start_session().OutputString(attrs=[])
        other = self.start_session().OutputString(attrs=[])
        status, headers, body = self.request("POST", "/logout", b"{}", Cookie=current)
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {"message"})
        self.assertTrue(body["message"])
        self.assertEqual(SimpleCookie(headers["Set-Cookie"])["session"]["max-age"], "0")
        self.assertEqual(self.request("GET", "/session", Cookie=current)[0], 401)
        self.assertEqual(self.request("POST", "/logout", b"{}")[0], 200)
        self.assertEqual(self.request("GET", "/session", Cookie=other)[0], 200)

    def test_invalid_body_and_untrusted_origin_do_not_end_session(self):
        cookie = self.start_session().OutputString(attrs=[])
        for payload, headers, expected in (
            (b"{", {}, 400),
            (b'{"name":"Leia"}', {}, 400),
            (b"{}", {"Origin": "https://other.example"}, 403),
        ):
            with self.subTest(payload=payload, headers=headers):
                status, response_headers, _ = self.request("POST", "/logout", payload, Cookie=cookie, **headers)
                self.assertEqual(status, expected)
                self.assertNotIn("Set-Cookie", response_headers)
                self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 200)

    def test_logout_during_password_change_prevents_commit_and_session_rotation(self):
        cookie = self.start_session().OutputString(attrs=[])
        self.commit.reset_mock()
        logout_statuses = []

        def logout():
            logout_statuses.append(self.request("POST", "/logout", b"{}", Cookie=cookie)[0])

        self.scenario.run.side_effect = logout
        status, headers, _ = self.request(
            "POST", "/profile/password",
            b'{"current_password":"example","new_password":"updated"}', Cookie=cookie,
        )
        self.assertEqual(logout_statuses, [200])
        self.assertEqual(status, 401)
        self.assertNotIn("Set-Cookie", headers)
        self.commit.assert_not_called()
        self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 401)
