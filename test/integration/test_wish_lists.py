import json
from concurrent.futures import ThreadPoolExecutor

from test.integration.api_test_case import ApiTestCase, origin


class WishListsTest(ApiTestCase):
    def sign_in(self, name="Лея"):
        status, headers, _ = self.post({"name": name, "password": "old"}, path="/login")
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def change(self, cookie, action, name="Позже", book_id=None):
        payload = {"action": action, "name": name}
        if book_id is not None:
            payload["book_id"] = book_id
        return self.request(
            "POST", "/profile/wish-lists", json.dumps(payload).encode(),
            Cookie=cookie, **{"Content-Type": "application/json"},
        )

    def lists(self, cookie):
        return self.request("GET", "/profile/wish-lists", Cookie=cookie)

    def test_create_add_and_read_keep_exact_name_and_book_order_after_restart(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        self.assertEqual(self.lists(cookie)[2], {"wish_lists": []})
        self.assertEqual(self.change(cookie, "create", " Позже ")[0], 201)
        self.assertEqual(self.change(cookie, "add", " Позже ", 2)[0], 200)
        self.assertEqual(self.change(cookie, "add", " Позже ", 1)[0], 200)
        status, headers, body = self.lists(cookie)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "application/json")
        self.assertEqual([item["name"] for item in body["wish_lists"]], [" Позже "])
        self.assertEqual([book["id"] for book in body["wish_lists"][0]["books"]], [2, 1])
        self.assertTrue(body["wish_lists"][0]["books"][0]["cover_file_name"])
        self.stop_api(self.api)
        self.start_api()
        restarted = self.sign_in()
        self.assertEqual(self.lists(restarted)[2], body)

    def test_remove_book_and_delete_list_persist_after_restart(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.change(cookie, "create")
        self.change(cookie, "add", book_id=2)
        self.change(cookie, "add", book_id=1)
        self.assertEqual(self.change(cookie, "remove_book", book_id=2)[0], 200)
        self.assertEqual([book["id"] for book in self.lists(cookie)[2]["wish_lists"][0]["books"]], [1])
        self.assertEqual(self.change(cookie, "delete")[0], 200)
        self.stop_api(self.api)
        self.start_api()
        self.assertEqual(self.lists(self.sign_in())[2], {"wish_lists": []})

    def test_each_user_sees_and_changes_only_own_lists(self):
        self.register("Лея", "old")
        self.register("Хан", "old")
        owner = self.sign_in()
        other = self.sign_in("Хан")
        self.assertEqual(self.change(owner, "create")[0], 201)
        self.assertEqual(self.lists(other)[2], {"wish_lists": []})
        self.assertEqual(self.change(other, "add", book_id=2)[0], 404)
        self.assertEqual(self.change(other, "delete")[0], 404)
        self.assertEqual([item["name"] for item in self.lists(owner)[2]["wish_lists"]], ["Позже"])

    def test_duplicate_and_missing_list_or_book_return_conflict_or_not_found(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.assertEqual(self.change(cookie, "create")[0], 201)
        self.assertEqual(self.change(cookie, "create")[0], 409)
        self.assertEqual(self.change(cookie, "add", "Нет", 2)[0], 404)
        self.assertEqual(self.change(cookie, "remove_book", "Нет", 2)[0], 404)
        self.assertEqual(self.change(cookie, "delete", "Нет")[0], 404)
        self.assertEqual(self.change(cookie, "add", book_id=999999)[0], 404)
        self.assertEqual(self.lists(cookie)[2], {"wish_lists": [{"name": "Позже", "books": []}]})

    def test_missing_or_invalid_session_cannot_read_or_change_lists(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        for invalid in (None, "session=invalid"):
            with self.subTest(cookie=invalid):
                headers = {"Cookie": invalid} if invalid is not None else {}
                self.assertEqual(self.request("GET", "/profile/wish-lists", **headers)[0], 401)
                self.assertEqual(self.request("POST", "/profile/wish-lists", json.dumps({
                    "action": "create", "name": "Позже",
                }).encode(),
                                              **headers, **{"Content-Type": "application/json"})[0], 401)
        self.assertEqual(self.lists(cookie)[2], {"wish_lists": []})

    def test_bad_json_and_client_supplied_owner_do_not_create_list(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        for payload in (
            b"{", b"\xff", b"[]", b"null", b'{"action":"create"}',
            {"action": "create", "name": " "}, {"action": "unknown", "name": "Позже"},
            {"action": "create", "name": "Позже", "user_id": 42},
            {"action": "add", "name": "Позже", "book_id": True},
            {"action": "add", "name": "Позже", "book_id": 0},
        ):
            with self.subTest(payload=payload):
                body = payload if type(payload) is bytes else json.dumps(payload).encode()
                self.assertEqual(self.request("POST", "/profile/wish-lists", body,
                                              Cookie=cookie, **{"Content-Type": "application/json"})[0], 400)
        self.assertEqual(self.lists(cookie)[2], {"wish_lists": []})

    def test_origin_content_type_size_query_and_preflight_are_enforced(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        body = json.dumps({"action": "create", "name": "Позже"}).encode()
        self.assertEqual(self.request("POST", "/profile/wish-lists", body,
                                      Cookie=cookie, Origin="http://foreign.invalid",
                                      **{"Content-Type": "application/json"})[0], 403)
        self.assertEqual(self.request("POST", "/profile/wish-lists", body,
                                      Cookie=cookie, **{"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("POST", "/profile/wish-lists", body.ljust(16 * 1024 + 1),
                                      Cookie=cookie, **{"Content-Type": "application/json"})[0], 413)
        self.assertEqual(self.request("GET", "/profile/wish-lists?name=%D0%9F%D0%BE%D0%B7%D0%B6%D0%B5", Cookie=cookie)[0], 400)
        status, headers, _ = self.request("OPTIONS", "/profile/wish-lists")
        self.assertEqual(status, 204)
        self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
        self.assertIn("POST", headers["Access-Control-Allow-Methods"])
        self.assertEqual(self.lists(cookie)[2], {"wish_lists": []})

    def test_unavailable_database_returns_service_unavailable(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.database.rename(self.database.with_suffix(".offline"))
        self.database.mkdir()
        self.assertEqual(self.lists(cookie)[0], 503)
        self.assertEqual(self.change(cookie, "create")[0], 503)

    def test_concurrent_duplicate_creates_only_one_list(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(lambda _: self.change(cookie, "create")[0], range(2)))
        self.assertEqual(sorted(statuses), [201, 409])
        self.assertEqual([item["name"] for item in self.lists(cookie)[2]["wish_lists"]], ["Позже"])
