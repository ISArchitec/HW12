import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

import database
from database import carts, offers
from database.offer_record import OfferRecord
from test.integration.api_test_case import ApiTestCase, origin


class CartTest(ApiTestCase):
    def sign_in(self, name="Лея"):
        status, headers, _ = self.post({"name": name, "password": "old"}, path="/login")
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def add(self, cookie, payload):
        body = payload if type(payload) is bytes else json.dumps(payload).encode()
        headers = {"Content-Type": "application/json"}
        if cookie is not None:
            headers["Cookie"] = cookie
        return self.request("POST", "/profile/cart/items", body, **headers)

    def test_authenticated_add_saves_requested_offer_and_quantity(self):
        self.assertEqual(self.register("Лея", "old")[0], 201)
        cookie = self.sign_in()
        status, headers, body = self.add(cookie, {"book_id": 1, "quantity": 2})
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "application/json")
        self.assertTrue(body["message"])
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            record = carts.get_cart(database.read_user_id("Лея"))
            self.assertEqual([(item.offer_id, item.quantity) for item in record.items], [(1, 2)])
            self.assertEqual(offers.get_offer(1).amount, 5)

    def test_repeated_add_accumulates_once_and_survives_restart(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 2})[0], 200)
        self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 3})[0], 200)
        self.stop_api(self.api)
        self.start_api()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            record = carts.get_cart(database.read_user_id("Лея"))
            self.assertEqual([(item.offer_id, item.quantity) for item in record.items], [(1, 5)])

    def test_concurrent_adds_accumulate_both_quantities(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        ready = Barrier(2, timeout=5)

        def add_once(_):
            ready.wait()
            return self.add(cookie, {"book_id": 1, "quantity": 1})[0]

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(add_once, range(2)))
        self.assertEqual(sorted(statuses), [200, 200])
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            record = carts.get_cart(database.read_user_id("Лея"))
            self.assertEqual([(item.offer_id, item.quantity) for item in record.items], [(1, 2)])

    def test_two_users_have_independent_carts(self):
        self.register("Лея", "old")
        self.register("Хан", "old")
        self.assertEqual(self.add(self.sign_in(), {"book_id": 1, "quantity": 2})[0], 200)
        self.assertEqual(self.add(self.sign_in("Хан"), {"book_id": 3, "quantity": 1})[0], 200)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            first = carts.get_cart(database.read_user_id("Лея"))
            second = carts.get_cart(database.read_user_id("Хан"))
            self.assertEqual([(item.offer_id, item.quantity) for item in first.items], [(1, 2)])
            self.assertEqual([(item.offer_id, item.quantity) for item in second.items], [(2, 1)])

    def test_missing_and_invalid_sessions_cannot_add(self):
        self.register("Лея", "old")
        for cookie in (None, "session=invalid"):
            with self.subTest(cookie=cookie):
                self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 1})[0], 401)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            self.assertIsNone(carts.get_cart(database.read_user_id("Лея")))

    def test_missing_book_and_book_without_offer_have_distinct_codes(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.assertEqual(self.add(cookie, {"book_id": 999999, "quantity": 1})[0], 404)
        self.assertEqual(self.add(cookie, {"book_id": 2, "quantity": 1})[0], 409)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            self.assertIsNone(carts.get_cart(database.read_user_id("Лея")))

    def test_exceeding_remaining_stock_does_not_change_cart(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 4})[0], 200)
        self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 2})[0], 409)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            record = carts.get_cart(database.read_user_id("Лея"))
            self.assertEqual([(item.offer_id, item.quantity) for item in record.items], [(1, 4)])

    def test_zero_stock_returns_conflict_without_creating_cart(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            offer = offers.get_offer(1)
            offers.save(OfferRecord(offer.id, offer.book_description_id, offer.price, offer.is_actual, 0))
        self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 1})[0], 409)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            self.assertIsNone(carts.get_cart(database.read_user_id("Лея")))

    def test_malformed_json_and_client_supplied_owner_are_rejected(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        for payload in (
            b"{", b"\xff", b"[]", {}, {"book_id": 1}, {"quantity": 1},
            {"book_id": 1, "quantity": 1, "user_id": 999},
            {"book_id": True, "quantity": 1}, {"book_id": 1, "quantity": 0},
            {"book_id": 1, "quantity": 2**63},
        ):
            with self.subTest(payload=payload):
                self.assertEqual(self.add(cookie, payload)[0], 400)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            self.assertIsNone(carts.get_cart(database.read_user_id("Лея")))

    def test_origin_content_type_size_query_and_preflight(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        body = b'{"book_id":1,"quantity":1}'
        self.assertEqual(self.request("POST", "/profile/cart/items", body, Cookie=cookie,
                                      Origin="http://foreign.invalid", **{"Content-Type": "application/json"})[0], 403)
        self.assertEqual(self.request("POST", "/profile/cart/items", body, Cookie=cookie,
                                      **{"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("POST", "/profile/cart/items", body.ljust(16 * 1024 + 1), Cookie=cookie,
                                      **{"Content-Type": "application/json"})[0], 413)
        self.assertEqual(self.request("POST", "/profile/cart/items?book_id=1", body, Cookie=cookie,
                                      **{"Content-Type": "application/json"})[0], 404)
        status, headers, _ = self.request("OPTIONS", "/profile/cart/items")
        self.assertEqual(status, 204)
        self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
        self.assertIn("POST", headers["Access-Control-Allow-Methods"])

    def test_unavailable_database_returns_service_unavailable(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.database.rename(self.database.with_suffix(".offline"))
        self.database.mkdir()
        self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 1})[0], 503)

    def test_corrupted_offer_price_returns_server_error(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            offer = offers.get_offer(1)
            offers.save(OfferRecord(offer.id, offer.book_description_id, "NaN", offer.is_actual, offer.amount))
        self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 1})[0], 500)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            self.assertIsNone(carts.get_cart(database.read_user_id("Лея")))

    def test_wrong_book_relation_returns_server_error(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            offer = offers.get_offer(1)
            offers.save(OfferRecord(offer.id, 3, offer.price, offer.is_actual, offer.amount))
        self.assertEqual(self.add(cookie, {"book_id": 1, "quantity": 1})[0], 500)
        with patch.dict(os.environ, DB_PATH=str(self.database)):
            self.assertIsNone(carts.get_cart(database.read_user_id("Лея")))
