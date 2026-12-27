import json
import os
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from threading import Barrier
from unittest.mock import patch

import database
from book.book_description import BookDescription
from book.sqlite_book_storage import SQLiteBookStorage
from book.sqlite_wish_list_storage import SQLiteWishListStorage
from book.wish_list import WishList
from database import carts, support_requests as support_records
from database.cart_item_record import CartItemRecord
from database.cart_record import CartRecord
from support.sqlite_support_request_storage import SQLiteSupportRequestStorage
from support.support_request import SupportRequest
from test.integration.api_test_case import ApiTestCase, origin


class ProfileTest(ApiTestCase):
    def login(self, name, password):
        return self.post({"name": name, "password": password}, path="/login")

    def sign_in(self, name="Лея", password="old"):
        status, headers, _ = self.login(name, password)
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def change(self, field, cookie, value, password="old"):
        payload = {"current_password": password, f"new_{field}": value}
        headers = {"Content-Type": "application/json"}
        if cookie:
            headers["Cookie"] = cookie
        return self.request("POST", f"/profile/{field}", json.dumps(payload).encode(), **headers)

    def test_changes_require_a_session_and_current_password(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        before = self.users()
        for field in ("name", "password"):
            with self.subTest(field=field):
                for invalid in (None, "session=invalid"):
                    self.assertEqual(self.change(field, invalid, "new")[0], 401)
                status, headers, body = self.change(field, cookie, "new", password="wrong")
                self.assertEqual(status, 403)
                self.assertTrue(body["error"])
                self.assertNotIn("Set-Cookie", headers)
        self.assertEqual(self.users(), before)
        self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 200)

    def test_invalid_or_unchanged_values_leave_account_intact(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        before = self.users()
        for field, unchanged in (("name", " Лея "), ("password", "old")):
            for value in ("", " \t", None, 1, False, [], {}, unchanged):
                with self.subTest(field=field, new_value=value):
                    self.assertEqual(self.change(field, cookie, value)[0], 400)
            for value in ("", " \t", None, 1):
                with self.subTest(field=field, current_password=value):
                    self.assertEqual(self.change(field, cookie, "new", password=value)[0], 400)
        self.assertEqual(self.users(), before)

    def test_profile_requests_reject_missing_fields_and_client_supplied_account(self):
        self.register("Лея", "old")
        self.register("Хан", "old")
        cookie = self.sign_in()
        before = self.users()
        for field in ("name", "password"):
            with self.subTest(field=field):
                for payload in (
                    {"current_password": "old"},
                    {f"new_{field}": "new"},
                    {"current_password": "old", f"new_{field}": "new", "name": "Хан"},
                ):
                    status, _, body = self.request(
                        "POST", f"/profile/{field}", json.dumps(payload).encode(),
                        Cookie=cookie, **{"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 400)
                    self.assertTrue(body["error"])
        self.assertEqual(self.users(), before)

    def test_profile_preflight_allows_ui_with_credentials(self):
        for field in ("name", "password"):
            with self.subTest(field=field):
                status, headers, _ = self.request("OPTIONS", f"/profile/{field}")
                self.assertEqual(status, 204)
                self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
                self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")
                self.assertIn("POST", headers["Access-Control-Allow-Methods"])

    def test_duplicate_name_does_not_replace_another_user(self):
        self.register("Лея", "old")
        self.register("Хан", "other")
        before = self.users()
        cookie = self.sign_in()
        status, headers, body = self.change("name", cookie, " Хан ")
        self.assertEqual(status, 409)
        self.assertIn("error", body)
        self.assertNotIn("Set-Cookie", headers)
        self.assertEqual(self.users(), before)
        self.assertEqual(self.request("GET", "/session", Cookie=cookie)[2], {"name": "Лея"})

    def test_rename_keeps_both_sessions_bound_to_same_account_after_name_reuse(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        first = self.sign_in()
        second = self.sign_in()
        status, headers, body = self.change("name", first, " Рей ")
        self.assertEqual((status, body), (200, {"name": "Рей"}))
        self.assertNotIn("Set-Cookie", headers)

        self.assertEqual(self.register("Лея", "old")[0], 201)
        other_user = self.sign_in()
        for cookie in (first, second):
            status, headers, body = self.request("GET", "/session", Cookie=cookie)
            self.assertEqual((status, body), (200, {"name": "Рей"}))
            self.assertNotIn("Set-Cookie", headers)

        status, headers, body = self.change("password", second, "new")
        self.assertEqual((status, body), (200, {"name": "Рей"}))
        replacement = SimpleCookie(headers["Set-Cookie"])["session"]
        self.assertTrue(replacement["httponly"])
        self.assertEqual(replacement["samesite"].lower(), "lax")
        for expired in (first, second):
            self.assertEqual(self.request("GET", "/session", Cookie=expired)[0], 401)
        current = replacement.OutputString(attrs=[])
        self.assertEqual(self.request("GET", "/session", Cookie=current)[2], {"name": "Рей"})
        self.assertEqual(self.request("GET", "/session", Cookie=other_user)[2], {"name": "Лея"})
        self.assertEqual(self.login("Рей", "new")[0], 200)
        self.assertEqual(self.login("Лея", "old")[0], 200)
        self.assertEqual(self.login("Лея", "new")[0], 401)

    def test_concurrent_password_changes_allow_only_one_session_to_succeed(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookies = (self.sign_in(), self.sign_in())
        passwords = ("first", "second")
        ready = Barrier(2, timeout=5)

        def change_password(cookie, password):
            ready.wait()
            return self.change("password", cookie, password)

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(change_password, cookies, passwords))
        statuses = [response[0] for response in responses]
        self.assertEqual(sorted(statuses), [200, 401])
        for cookie in cookies:
            self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 401)
        self.assertNotIn("Set-Cookie", responses[statuses.index(401)][1])
        self.assertEqual(self.login("Лея", passwords[statuses.index(200)])[0], 200)
        self.assertEqual(self.login("Лея", passwords[statuses.index(401)])[0], 401)

    def test_profile_changes_persist_across_restart_and_keep_password_spaces(self):
        self.register("Лея", "old")
        original_hash = self.users()[0][1]
        cookie = self.sign_in()
        status, _, _ = self.change("name", cookie, " Рей ")
        self.assertEqual(status, 200)
        self.assertEqual(self.users(), [("Рей", original_hash)])
        self.assertEqual(self.change("password", cookie, " new ")[0], 200)
        self.assertNotEqual(self.users()[0][1].split("$")[4], original_hash.split("$")[4])
        self.stop_api(self.api)
        self.start_api()
        self.assertEqual(self.login("Лея", "old")[0], 401)
        self.assertEqual(self.login("Рей", "old")[0], 401)
        self.assertEqual(self.login("Рей", "new")[0], 401)
        self.assertEqual(self.login("Рей", " new ")[0], 200)

    def test_password_change_rejects_credentials_that_would_exceed_login_body_limit(self):
        name = "a" * 9000
        self.assertEqual(self.register(name, "old")[0], 201)
        cookie = self.sign_in(name)
        status, headers, body = self.change("password", cookie, "p" * 9000)
        self.assertEqual(status, 413)
        self.assertTrue(body["error"])
        self.assertNotIn("Set-Cookie", headers)
        self.assertEqual(self.login(name, "old")[0], 200)

    def remove_profile(self, cookie, payload):
        return self.request(
            "POST", "/profile/remove", json.dumps(payload).encode(),
            Cookie=cookie, **{"Content-Type": "application/json"},
        )

    def test_removal_revokes_only_deleted_users_sessions_even_after_registration(self):
        self.register("Хан", "old")
        self.register("Лея", "old")
        other = self.sign_in("Хан")
        first, second = self.sign_in(), self.sign_in()
        status, headers, body = self.remove_profile(first, {"current_password": "old"})
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {"message"})
        self.assertTrue(body["message"])
        cleared = SimpleCookie(headers["Set-Cookie"])["session"]
        self.assertEqual(cleared["max-age"], "0")
        self.assertEqual(cleared["path"], "/")
        self.assertEqual(self.login("Лея", "old")[0], 401)
        self.assertEqual(self.register("Лея", "new")[0], 201)
        self.assertEqual(self.login("Лея", "new")[0], 200)
        for cookie in (first, second):
            self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 401)
        self.assertEqual(self.request("GET", "/session", Cookie=other)[2], {"name": "Хан"})
        self.assertEqual(self.login("Хан", "old")[0], 200)

    def test_removal_requires_session_and_only_current_password(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        before = self.users()
        self.assertEqual(self.post({"current_password": "old"}, path="/profile/remove")[0], 401)
        self.assertEqual(self.remove_profile(cookie, {"current_password": "wrong"})[0], 403)
        for payload in ({}, {"current_password": " "}, {"current_password": 1},
                        {"current_password": "old", "name": "Хан"}):
            with self.subTest(payload=payload):
                self.assertEqual(self.remove_profile(cookie, payload)[0], 400)
        self.assertEqual(self.users(), before)
        self.assertEqual(self.request("GET", "/session", Cookie=cookie)[0], 200)

    def test_removal_clears_wish_lists_before_account_name_is_reused(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            user_id = database.read_user_id("Лея")
            lists = SQLiteWishListStorage(SQLiteBookStorage())
            lists.save(WishList("Позже", user_id, storage=lists, books=(BookDescription(2, 0),)))
            self.assertEqual(self.remove_profile(cookie, {"current_password": "old"})[0], 200)
            self.assertEqual(lists.find(user_id, ""), [])
            self.assertEqual(self.register("Лея", "new")[0], 201)
            replacement_id = database.read_user_id("Лея")
            self.assertEqual(lists.find(replacement_id, ""), [])

    def test_failed_removal_keeps_users_wish_list_and_books(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            user_id = database.read_user_id("Лея")
            lists = SQLiteWishListStorage(SQLiteBookStorage())
            lists.save(WishList("Позже", user_id, storage=lists, books=(BookDescription(2, 0),)))
            self.assertEqual(self.remove_profile(cookie, {"current_password": "wrong"})[0], 403)
            saved = lists.get_wish_list(user_id, "Позже")
            self.assertEqual([book.id for book in saved.get_books()], [2])

    def test_removal_clears_saved_cart_and_items(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            user_id = database.read_user_id("Лея")
            record = CartRecord(user_id, (CartItemRecord(1, 2),))
            carts.save(record)
            self.assertEqual(carts.get_cart(user_id), record)
            self.assertEqual(self.remove_profile(cookie, {"current_password": "old"})[0], 200)
            self.assertFalse(carts.exists(user_id))
            self.assertIsNone(carts.get_cart(user_id))

    def test_reused_numeric_user_id_does_not_inherit_removed_cart(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            former_id = database.read_user_id("Лея")
            carts.save(CartRecord(former_id, (CartItemRecord(1, 2),)))
            self.assertEqual(self.remove_profile(cookie, {"current_password": "old"})[0], 200)
            self.assertEqual(self.register("Рей", "new")[0], 201)
            replacement_id = database.read_user_id("Рей")
            self.assertEqual(replacement_id, former_id)
            self.assertIsNone(carts.get_cart(replacement_id))

    def test_failed_removal_keeps_saved_cart_and_items(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            user_id = database.read_user_id("Лея")
            record = CartRecord(user_id, (CartItemRecord(1, 2),))
            carts.save(record)
            self.assertEqual(self.remove_profile(cookie, {"current_password": "wrong"})[0], 403)
            self.assertEqual(carts.get_cart(user_id), record)

    def test_removing_one_user_preserves_other_users_cart(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        self.assertEqual(self.register("Хан", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            owner_id = database.read_user_id("Лея")
            other_id = database.read_user_id("Хан")
            carts.save(CartRecord(owner_id, (CartItemRecord(1, 2),)))
            other_cart = CartRecord(other_id, (CartItemRecord(2, 1),))
            carts.save(other_cart)
            self.assertEqual(self.remove_profile(cookie, {"current_password": "old"})[0], 200)
            self.assertIsNone(carts.get_cart(owner_id))
            self.assertEqual(carts.get_cart(other_id), other_cart)

    def test_removal_anonymizes_support_request_without_erasing_answer_or_other_owner(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        self.assertEqual(self.register("Хан", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            owner_id = database.read_user_id("Лея")
            other_id = database.read_user_id("Хан")
            requests = SQLiteSupportRequestStorage()
            own = SupportRequest(0, "Нужна помощь", owner_id)
            own.set_answer("Вот ответ")
            other = SupportRequest(0, "Другой вопрос", other_id)
            requests.save(own)
            requests.save(other)
            self.assertEqual(self.remove_profile(cookie, {"current_password": "old"})[0], 200)
            saved_own = requests.get_support_request(own.id)
            saved_other = requests.get_support_request(other.id)
            self.assertEqual((saved_own.id, saved_own.text, saved_own.user_id, saved_own.get_answer()),
                             (own.id, "Нужна помощь", None, "Вот ответ"))
            self.assertEqual((saved_other.id, saved_other.text, saved_other.user_id, saved_other.get_answer()),
                             (other.id, "Другой вопрос", other_id, None))
            self.assertEqual(support_records.for_user(owner_id), [])

    def test_reused_name_does_not_inherit_removed_users_support_request(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            former_id = database.read_user_id("Лея")
            requests = SQLiteSupportRequestStorage()
            request = SupportRequest(0, "Старый вопрос", former_id)
            requests.save(request)
            self.assertEqual(self.remove_profile(cookie, {"current_password": "old"})[0], 200)
            self.assertEqual(self.register("Лея", "new")[0], 201)
            replacement_id = database.read_user_id("Лея")
            self.assertEqual(support_records.for_user(replacement_id), [])
            self.assertIsNone(requests.get_support_request(request.id).user_id)

    def test_failed_removal_keeps_support_request_and_author(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            owner_id = database.read_user_id("Лея")
            requests = SQLiteSupportRequestStorage()
            request = SupportRequest(0, "Нужна помощь", owner_id)
            request.set_answer("Ответ")
            requests.save(request)
            self.assertEqual(self.remove_profile(cookie, {"current_password": "wrong"})[0], 403)
            saved = requests.get_support_request(request.id)
            self.assertEqual((saved.text, saved.user_id, saved.get_answer()),
                             ("Нужна помощь", owner_id, "Ответ"))
            self.assertEqual(database.read_user_name(owner_id), "Лея")
