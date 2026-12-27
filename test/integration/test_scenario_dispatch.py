import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import database

from test.integration.handler_test_case import HandlerTestCase


class ScenarioDispatchTest(HandlerTestCase):
    def sign_in(self):
        self.scenario.run.return_value = None
        status, headers, _ = self.request(
            "POST", "/login", b'{"name":"Leia","password":"example"}',
        )
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def test_post_uses_scenario_message_without_changing_creation_status(self):
        for path, body, expected_command, expected_parameters, expected_status in (
            ("/register", b'{"name":"Leia","password":"example"}', "register", ["Leia", "example"], 201),
            ("/books/reviews", b'{"id":7,"text":"Review","rating":5}', "add_review", ["17", "7", "Review", "5"], 201),
            ("/profile/support-requests", b'{"text":"Question"}', "support_requests", ["17", "create", "Question"], 201),
            ("/profile/wish-lists", b'{"action":"create","name":"Later"}', "wish_lists", ["17", "create", "Later"], 201),
            ("/profile/wish-lists", b'{"action":"add","name":"Later","book_id":7}', "wish_lists", ["17", "add", "Later", "7"], 200),
            ("/profile/wish-lists", b'{"action":"remove_book","name":"Later","book_id":7}', "wish_lists", ["17", "remove_book", "Later", "7"], 200),
            ("/profile/wish-lists", b'{"action":"delete","name":"Later"}', "wish_lists", ["17", "delete", "Later"], 200),
            ("/profile/cart/items", b'{"book_id":7,"quantity":2}', "add_to_cart", ["17", "7", "2"], 200),
        ):
            with self.subTest(path=path, body=body):
                cookie = self.sign_in() if path != "/register" else ""
                self.factory.create.reset_mock()
                self.scenario.run.return_value = "Сообщение сценария."
                status, _, response = self.request("POST", path, body, Cookie=cookie)
                self.assertEqual((status, response), (expected_status, {"message": "Сообщение сценария."}))
                self.factory.create.assert_called_once_with(expected_command, expected_parameters)

    def test_profile_commands_select_response_and_cookie_action(self):
        self.scenario.run.return_value = None
        status, headers, response = self.request(
            "POST", "/login", b'{"name":" Leia ","password":"example"}',
        )
        self.assertEqual((status, response), (200, {"name": "Leia"}))
        self.load_user_id.assert_called_once_with("Leia")
        cookie = headers["Set-Cookie"].split(";", 1)[0]

        for path, body, command, parameters, message, expected_response, expect_cookie in (
            ("/profile/name", b'{"current_password":"example","new_name":" Rey "}', "change_name", ["Leia", "example", " Rey "], None, {"name": "Rey"}, False),
            ("/profile/password", b'{"current_password":"example","new_password":"updated"}', "change_password", ["Leia", "example", "updated"], None, {"name": "Leia"}, True),
            ("/profile/remove", b'{"current_password":"updated"}', "remove_user", ["Leia", "updated"], "Removed by scenario.", {"message": "Removed by scenario."}, True),
        ):
            with self.subTest(path=path):
                self.factory.create.reset_mock()
                self.scenario.run.return_value = message
                status, response_headers, response = self.request("POST", path, body, Cookie=cookie)
                self.assertEqual((status, response), (200, expected_response))
                self.factory.create.assert_called_once_with(command, parameters)
                self.assertEqual("Set-Cookie" in response_headers, expect_cookie)
                if path == "/profile/password":
                    cookie = response_headers["Set-Cookie"].split(";", 1)[0]
                elif path == "/profile/remove":
                    self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 401)

    def test_get_routes_run_scenarios_with_session_user(self):
        cookie = self.sign_in()
        for path, expected_command, expected_parameters, expected_response in (
            ("/profile/reviews", "own_reviews", ["17"], {"reviews": []}),
            ("/profile/reviews?book_id=7", "own_reviews", ["17", "7"], {"reviews": []}),
            ("/profile/wish-lists", "wish_lists", ["17", "list"], {"wish_lists": []}),
            ("/profile/support-requests", "support_requests", ["17", "list"], {"support_requests": []}),
        ):
            with self.subTest(path=path):
                self.factory.create.reset_mock()
                status, _, response = self.request("GET", path, Cookie=cookie)
                self.assertEqual((status, response), (200, expected_response))
                self.factory.create.assert_called_once_with(expected_command, expected_parameters)

    def test_delete_uses_scenario_message_and_review_id(self):
        cookie = self.sign_in()
        self.factory.create.reset_mock()
        self.scenario.run.return_value = "Удалено сценарием."
        status, _, response = self.request("DELETE", "/profile/reviews/11", Cookie=cookie)
        self.assertEqual((status, response), (200, {"message": "Удалено сценарием."}))
        self.factory.create.assert_called_once_with("delete_review", ["17", "11"])

    def test_deleted_account_during_review_submission_returns_unauthorized(self):
        cookie = self.sign_in()
        self.scenario.run.side_effect = PermissionError("User not found")
        status, _, response = self.request(
            "POST", "/books/reviews", b'{"id":7,"text":"Review","rating":5}', Cookie=cookie,
        )
        self.assertEqual((status, response), (401, {"error": "Нет активного сеанса."}))

    def test_invalid_review_filter_precedes_session_check(self):
        status, _, response = self.request("GET", "/profile/reviews?book_id=bad")
        self.assertEqual((status, response), (400, {"error": "Укажите номер книги."}))
        self.factory.create.assert_not_called()

    def test_missing_scenario_message_returns_generic_server_error(self):
        self.scenario.run.return_value = None
        status, _, response = self.request(
            "POST", "/register", b'{"name":"Leia","password":"example"}',
        )
        self.assertEqual((status, response), (500, {"error": "Внутренняя ошибка сервера."}))

    def test_login_scenario_rejects_message_without_changing_session(self):
        cookie = self.sign_in()
        self.scenario.run.return_value = "Unexpected message"
        status, headers, response = self.request(
            "POST", "/login", b'{"name":"Leia","password":"example"}', Cookie=cookie,
        )
        self.assertEqual((status, response), (500, {"error": "Внутренняя ошибка сервера."}))
        self.assertNotIn("Set-Cookie", headers)
        self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 200)

    def test_read_scenario_rejects_unexpected_message(self):
        cookie = self.sign_in()
        self.scenario.run.return_value = "Unexpected message"
        status, _, response = self.request("GET", "/profile/wish-lists", Cookie=cookie)
        self.assertEqual((status, response), (500, {"error": "Внутренняя ошибка сервера."}))

    def test_unexpected_scenario_value_error_returns_generic_server_error(self):
        cookie = self.sign_in()
        self.scenario.run.side_effect = ValueError("Broken model invariant")
        status, _, response = self.request(
            "POST", "/profile/cart/items", b'{"book_id":7,"quantity":2}', Cookie=cookie,
        )
        self.assertEqual((status, response), (500, {"error": "Внутренняя ошибка сервера."}))


class ScenarioRollbackTest(HandlerTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database_path = Path(directory.name) / "users.sqlite3"
        environment = patch.dict(os.environ, DB_PATH=str(self.database_path))
        environment.start()
        self.addCleanup(environment.stop)
        database.initialize()
        self.transaction = database.transaction
        super().setUp()

    def test_scenario_error_rolls_back_partial_write(self):
        def write_then_fail():
            database.insert_user(database.UserCredentials("Leia", "hash"))
            raise RuntimeError("write failed")

        self.scenario.run.side_effect = write_then_fail
        status, _, _ = self.request(
            "POST", "/register", b'{"name":"Leia","password":"example"}',
        )
        self.assertEqual(status, 503)
        self.assertIsNone(database.read_user_id("Leia"))
