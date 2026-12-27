import json
import sqlite3
from contextlib import closing

from test.integration.api_test_case import ApiTestCase


class ProfileReviewsTest(ApiTestCase):
    def sign_in(self, name):
        status, headers, _ = self.post({"name": name, "password": "old"}, path="/login")
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def submit(self, cookie, payload, path="/books/reviews"):
        return self.request(
            "POST", path, json.dumps(payload).encode(),
            Cookie=cookie, **{"Content-Type": "application/json"},
        )[0]

    def history(self, cookie):
        status, _, body = self.request("GET", "/profile/reviews", Cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {"reviews"})
        return body["reviews"]

    def test_requires_active_session(self):
        self.assertEqual(self.request("GET", "/profile/reviews")[0], 401)
        self.assertEqual(self.request("GET", "/profile/reviews", Cookie="session=invalid")[0], 401)

    def test_only_own_reviews_in_all_moderation_states_survive_restart(self):
        self.register("Хан", "old")
        self.register("Лея", "old")
        other = self.sign_in("Хан")
        author = self.sign_in("Лея")
        self.assertEqual(self.submit(other, {"id": 2, "text": "Чужой отзыв", "rating": 1}), 201)
        self.assertEqual(self.history(author), [])
        expected = []
        for book_id, text, rating, state in (
            (2, "Ожидает проверки", 5, "New"),
            (3, "Опубликован", 4, "Accepted"),
            (4, "Отклонён", 2, "Declined"),
        ):
            self.assertEqual(self.submit(author, {"id": book_id, "text": text, "rating": rating}), 201)
            with closing(sqlite3.connect(self.database)) as db, db:
                review_id, = db.execute("SELECT id FROM reviews WHERE text = ?", (text,)).fetchone()
                if state != "New":
                    db.execute("UPDATE reviews SET moderation_status = ? WHERE id = ?", (state, review_id))
            expected.append({
                "id": review_id, "text": text, "rating": rating,
                "moderation_status": state, "book_description_id": book_id,
            })
        self.assertCountEqual(self.history(author), expected)
        self.assertEqual([review["text"] for review in self.history(other)], ["Чужой отзыв"])
        self.stop_api(self.api)
        self.start_api()
        self.assertCountEqual(self.history(self.sign_in("Лея")), expected)

    def test_book_filter_returns_only_own_reviews_in_all_states(self):
        self.register("Лея", "old")
        self.register("Хан", "old")
        author = self.sign_in("Лея")
        other = self.sign_in("Хан")
        review_ids = {state: self.create_review(author, state) for state in ("New", "Accepted", "Declined")}
        self.assertEqual(self.submit(author, {"id": 3, "text": "Другая книга", "rating": 5}), 201)
        self.assertEqual(self.submit(other, {"id": 2, "text": "Чужой отзыв", "rating": 5}), 201)
        status, _, body = self.request("GET", "/profile/reviews?book_id=2", Cookie=author)
        self.assertEqual(status, 200)
        self.assertEqual(body, {"reviews": [
            {"id": review_ids[state], "text": f"Отзыв {state}", "rating": 4,
             "moderation_status": state, "book_description_id": 2}
            for state in ("New", "Accepted", "Declined")
        ]})

    def test_book_filter_returns_empty_when_only_another_user_reviewed_it(self):
        self.register("Лея", "old")
        self.register("Хан", "old")
        author = self.sign_in("Лея")
        other = self.sign_in("Хан")
        self.assertEqual(self.submit(author, {"id": 2, "text": "Моя другая книга", "rating": 5}), 201)
        self.assertEqual(self.submit(other, {"id": 3, "text": "Чужая книга", "rating": 5}), 201)
        status, _, body = self.request("GET", "/profile/reviews?book_id=3", Cookie=author)
        self.assertEqual((status, body), (200, {"reviews": []}))

    def test_book_filter_requires_active_session(self):
        path = "/profile/reviews?book_id=2"
        self.assertEqual(self.request("GET", path)[0], 401)
        self.assertEqual(self.request("GET", path, Cookie="session=invalid")[0], 401)

    def test_book_filter_rejects_malformed_query_parameters(self):
        self.register("Лея", "old")
        cookie = self.sign_in("Лея")
        for query in (
            "book_id", "book_id=", "book_id=x", "book_id=0", "book_id=-1",
            f"book_id={2**63}", "book_id=" + "9" * 92,
            "book_id=2&book_id=3", "unknown=2", "book_id=2&unknown=3",
        ):
            with self.subTest(query=query[:35]):
                self.assertEqual(self.request("GET", "/profile/reviews?" + query, Cookie=cookie)[0], 400)

    def test_oversized_book_filter_returns_server_error_before_session_check(self):
        query = "book_id=" + "9" * 93
        self.assertEqual(self.request("GET", "/profile/reviews?" + query)[0], 500)

    def test_removed_account_history_is_not_inherited_by_reused_name(self):
        self.register("Лея", "old")
        cookie = self.sign_in("Лея")
        self.assertEqual(self.submit(cookie, {"id": 2, "text": "Личный отзыв", "rating": 1}), 201)
        self.assertEqual(len(self.history(cookie)), 1)
        self.assertEqual(self.submit(cookie, {"current_password": "old"}, "/profile/remove"), 200)
        self.assertEqual(self.request("GET", "/profile/reviews", Cookie=cookie)[0], 401)
        self.assertEqual(self.register("Лея", "old")[0], 201)
        self.assertEqual(self.history(self.sign_in("Лея")), [])

    def create_review(self, cookie, state):
        payload = {"id": 2, "text": f"Отзыв {state}", "rating": 4}
        self.assertEqual(self.submit(cookie, payload), 201)
        with closing(sqlite3.connect(self.database)) as db, db:
            review_id, = db.execute("SELECT id FROM reviews WHERE text = ?", (payload["text"],)).fetchone()
            if state != "New":
                db.execute("UPDATE reviews SET moderation_status = ? WHERE id = ?", (state, review_id))
        return review_id

    def public_reviews(self, cookie):
        status, _, book = self.request(
            "POST", "/books/details", b'{"id":2}', Cookie=cookie, **{"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        return book["reviews"]

    def test_delete_own_unpublished_reviews_keeps_published_review(self):
        self.register("Лея", "old")
        cookie = self.sign_in("Лея")
        accepted = self.create_review(cookie, "Accepted")
        for state in ("New", "Declined"):
            with self.subTest(state=state):
                review_id = self.create_review(cookie, state)
                path = f"/profile/reviews/{review_id}"
                status, _, body = self.request("DELETE", path, Cookie=cookie)
                self.assertEqual(status, 200)
                self.assertEqual(set(body), {"message"})
                self.assertTrue(body["message"])
                self.assertEqual([r["id"] for r in self.history(cookie)], [accepted])
                self.assertEqual([r["id"] for r in self.public_reviews(cookie)], [accepted])
                with closing(sqlite3.connect(self.database)) as db:
                    self.assertIsNone(db.execute("SELECT id FROM reviews WHERE id = ?", (review_id,)).fetchone())
                self.assertEqual(self.request("DELETE", path, Cookie=cookie)[0], 404)

    def test_delete_requires_owner_and_unpublished_status(self):
        self.register("Лея", "old")
        self.register("Хан", "old")
        author = self.sign_in("Лея")
        other = self.sign_in("Хан")
        pending = self.create_review(author, "New")
        accepted = self.create_review(author, "Accepted")
        before = self.history(author)
        self.assertEqual(self.request("DELETE", f"/profile/reviews/{pending}")[0], 401)
        self.assertEqual(self.request("DELETE", f"/profile/reviews/{pending}", Cookie=other)[0], 403)
        status, _, _ = self.request("DELETE", f"/profile/reviews/{pending}", Cookie=author, Origin="https://other.example")
        self.assertEqual(status, 403)
        self.assertEqual(self.request("DELETE", f"/profile/reviews/{accepted}", Cookie=author)[0], 403)
        self.assertCountEqual(self.history(author), before)
        self.assertEqual([r["id"] for r in self.public_reviews(author)], [accepted])

    def test_delete_distinguishes_invalid_and_missing_ids(self):
        self.register("Лея", "old")
        cookie = self.sign_in("Лея")
        for value in ("0", "-1", "abc", "1.5", str(2**63), "9" * 4301):
            with self.subTest(value=value[:20]):
                self.assertEqual(self.request("DELETE", f"/profile/reviews/{value}", Cookie=cookie)[0], 400)
        self.assertEqual(self.request("DELETE", f"/profile/reviews/{2**63 - 1}", Cookie=cookie)[0], 404)

    def test_delete_preflight_permits_credentialed_request_from_ui(self):
        status, headers, _ = self.request(
            "OPTIONS", "/profile/reviews/17", **{"Access-Control-Request-Method": "DELETE"},
        )
        self.assertEqual(status, 204)
        self.assertIn("DELETE", headers["Access-Control-Allow-Methods"])
        self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")

    def test_failed_delete_rolls_back_removed_row(self):
        self.register("Лея", "old")
        cookie = self.sign_in("Лея")
        review_id = self.create_review(cookie, "New")
        before = self.history(cookie)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("""
                CREATE TRIGGER fail_after_delete AFTER DELETE ON reviews
                BEGIN SELECT RAISE(FAIL, 'Delete failed'); END
            """)
        status, _, body = self.request("DELETE", f"/profile/reviews/{review_id}", Cookie=cookie)
        self.assertEqual(status, 503)
        self.assertTrue(body["error"])
        self.assertEqual(self.history(cookie), before)

    def test_repeated_delete_of_old_id_cannot_delete_next_review_by_same_author(self):
        self.register("Лея", "old")
        cookie = self.sign_in("Лея")
        old_id = self.create_review(cookie, "New")
        path = f"/profile/reviews/{old_id}"
        self.assertEqual(self.request("DELETE", path, Cookie=cookie)[0], 200)
        new_id = self.create_review(cookie, "New")
        self.assertGreater(new_id, old_id)
        self.assertEqual(self.request("DELETE", path, Cookie=cookie)[0], 404)
        self.assertEqual([r["id"] for r in self.history(cookie)], [new_id])
