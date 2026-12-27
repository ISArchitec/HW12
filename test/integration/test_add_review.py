import json
import sqlite3
from contextlib import closing

from test.integration.api_test_case import ApiTestCase


class AddReviewTest(ApiTestCase):
    def sign_in(self):
        status, headers, _ = self.post({"name": "Лея", "password": "old"}, path="/login")
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def submit(self, cookie, payload, path="/books/reviews"):
        return self.request(
            "POST", path, json.dumps(payload).encode(),
            Cookie=cookie, **{"Content-Type": "application/json"},
        )

    def test_new_review_uses_session_author_and_stays_hidden_until_accepted(self):
        self.register("Хан", "old")
        self.register("Лея", "old")
        text = "Первое впечатление.\n" + "Подробности. " * 30 + "Конец."
        status, _, body = self.submit(self.sign_in(), {"id": 2, "text": f" {text} ", "rating": 5})
        self.assertEqual(status, 201)
        self.assertTrue(body["message"])
        self.stop_api(self.api)
        self.start_api()
        cookie = self.sign_in()
        with closing(sqlite3.connect(self.database)) as db:
            row, = db.execute("""
                SELECT r.id, r.text, r.rating, r.moderation_status, u.name
                FROM reviews r JOIN users u ON u.id = r.user_id WHERE r.book_description_id = 2
            """)
        self.assertEqual(row[1:], (text, 5, "New", "Лея"))
        for state in ("New", "Accepted"):
            with self.subTest(state=state):
                if state == "Accepted":
                    with closing(sqlite3.connect(self.database)) as db, db:
                        db.execute("UPDATE reviews SET moderation_status = 'Accepted' WHERE id = ?", (row[0],))
                _, _, book = self.submit(cookie, {"id": 2}, "/books/details")
                _, _, result = self.submit(cookie, {"name": "Каренина"}, "/books/search")
                expected = [{"id": row[0], "text": text, "rating": 5}] if state == "Accepted" else []
                self.assertEqual(book["reviews"], expected)
                self.assertEqual(result["books"][0]["rating"], 5 if state == "Accepted" else None)

    def test_invalid_requests_never_create_reviews(self):
        self.register("Лея", "old")
        data = {"id": 2, "text": "Отзыв", "rating": 1}
        self.assertEqual(self.post(data, path="/books/reviews")[0], 401)
        cookie = self.sign_in()
        self.assertEqual(self.submit(cookie, dict(data, id=2**63 - 1))[0], 404)
        for changes in ({"text": " "}, {"rating": 0}, {"rating": 6}, {"user_id": 1}, {"moderation_status": "Accepted"}):
            with self.subTest(changes=changes):
                self.assertEqual(self.submit(cookie, data | changes)[0], 400)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertIsNone(db.execute("SELECT id FROM reviews WHERE book_description_id = 2").fetchone())

    def test_incomplete_accepted_review_returns_generic_error_for_details_and_search(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE reviews SET rating = NULL WHERE id = 1")
        for path, payload in (("/books/details", {"id": 1}), ("/books/search", {"name": "Война"})):
            with self.subTest(path=path):
                status, _, error = self.submit(cookie, payload, path)
                self.assertEqual((status, error), (500, {"error": "Внутренняя ошибка сервера."}))

    def test_failed_insert_returns_503_and_rolls_back_new_review(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("""
                CREATE TRIGGER fail_after_review AFTER INSERT ON reviews
                BEGIN SELECT RAISE(FAIL, 'Insert failed'); END
            """)
        status, _, error = self.submit(cookie, {"id": 2, "text": "Отзыв", "rating": 5})
        self.assertEqual(status, 503)
        self.assertTrue(error["error"])
        with closing(sqlite3.connect(self.database)) as db:
            self.assertIsNone(db.execute("SELECT id FROM reviews WHERE book_description_id = 2").fetchone())
