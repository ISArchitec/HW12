import os
import sqlite3
import tempfile
import unittest
from base64 import b64decode
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

from database import images
from test.integration.api_test_case import ApiTestCase, origin, root
from test.integration.handler_test_case import HandlerTestCase


class ImageImportTest(unittest.TestCase):
    def test_import_only_regular_image_files_and_preserve_existing_content(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, DB_PATH=str(Path(directory) / "books.sqlite3")
        ):
            covers = Path(directory) / "covers"
            covers.mkdir()
            media_types = {"JPG": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
                           "webp": "image/webp", "svg": "image/svg+xml"}
            for extension in media_types:
                (covers / f"cover.{extension}").write_bytes(b"first")
            (covers / "notes.txt").write_text("notes")
            (covers / "dir.png").mkdir()
            (covers / "link.png").symlink_to(covers / "cover.png")
            images.initialize(covers)
            (covers / "cover.png").write_bytes(b"changed")
            images.initialize(covers)
            for extension, media_type in media_types.items():
                with self.subTest(extension=extension):
                    self.assertEqual(images.get_image(f"cover.{extension}"), (media_type, b"first"))
            for filename in ("notes.txt", "dir.png", "link.png"):
                with self.subTest(filename=filename), self.assertRaises(KeyError):
                    images.get_image(filename)


class ImageApiTest(ApiTestCase):
    def sign_in(self):
        status, headers, _ = self.post({"name": "Лея", "password": "old"}, path="/login")
        self.assertEqual(status, 200)
        return headers["Set-Cookie"].split(";", 1)[0]

    def test_every_sample_book_has_a_matching_image_in_sqlite_and_api(self):
        self.register("Лея", "old")
        cookie = self.sign_in()
        with closing(sqlite3.connect(self.database)) as db:
            rows = db.execute("""
                SELECT b.id, b.cover_file_name, i.media_type, i.content
                FROM book_descriptions b LEFT JOIN images i ON i.filename = b.cover_file_name
            """).fetchall()
        self.assertGreaterEqual(len(rows), 6)
        for book_id, filename, media_type, content in rows:
            with self.subTest(book_id=book_id):
                self.assertTrue(filename)
                self.assertEqual(media_type, "image/svg+xml")
                self.assertEqual(content, (root / "database" / "covers" / filename).read_bytes())
                status, headers, body = self.request("GET", "/images/" + quote(filename), Cookie=cookie)
                self.assertEqual(status, 200)
                self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
                self.assertEqual(headers["Access-Control-Allow-Credentials"], "true")
                self.assertEqual(body["media_type"], media_type)
                self.assertEqual(b64decode(body["content_base64"], validate=True), content)

    def test_image_requires_session_and_unknown_filename_returns_404(self):
        self.assertEqual(self.request("GET", "/images/war-and-peace.svg")[0], 401)
        self.register("Лея", "old")
        cookie = self.sign_in()
        self.assertEqual(self.request("GET", "/images/missing.svg", Cookie=cookie)[0], 404)

    def test_restart_serves_custom_sqlite_bytes_even_when_seed_file_exists(self):
        self.stop_api(self.api)
        content = b'<svg xmlns="http://www.w3.org/2000/svg"><title>Custom</title></svg>'
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE images SET content = ? WHERE filename = 'war-and-peace.svg'", (content,))
        self.start_api()
        self.register("Лея", "old")
        status, _, body = self.request("GET", "/images/war-and-peace.svg", Cookie=self.sign_in())
        self.assertEqual(status, 200)
        self.assertEqual(b64decode(body["content_base64"], validate=True), content)

    def test_upgrade_preserves_user_book_reviews_and_unpriced_offer(self):
        self.register("Лея", "old")
        self.stop_api(self.api)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("DROP TABLE images")
            db.execute("UPDATE offers SET price = NULL WHERE book_description_id = 3")
            db.execute("UPDATE book_descriptions SET author = 'Автор' WHERE id = 1")
            db.execute("UPDATE reviews SET text = 'Старый отзыв' WHERE id = 1")
        self.start_api()
        cookie = self.sign_in()
        status, _, book = self.request(
            "POST", "/books/details", b'{"id":1}', Cookie=cookie, **{"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual((book["has_offer"], book["price"]), (True, "799.90"))
        self.assertEqual(book["author"], "Автор")
        self.assertIn("Старый отзыв", [review["text"] for review in book["reviews"]])
        self.assertEqual(self.request("GET", "/images/" + book["cover_file_name"], Cookie=cookie)[0], 200)
        status, _, error = self.request(
            "POST", "/books/details", b'{"id":3}', Cookie=cookie, **{"Content-Type": "application/json"},
        )
        self.assertEqual((status, error), (500, {"error": "Внутренняя ошибка сервера."}))
        with closing(sqlite3.connect(self.database)) as db:
            row = db.execute("SELECT price, is_actual FROM offers WHERE book_description_id = 3").fetchone()
        self.assertEqual(row, (None, 1))


class ImageHandlerTest(HandlerTestCase):
    def test_decoded_filename_reaches_storage_and_failure_returns_503(self):
        _, headers, _ = self.request("POST", "/login", b'{"name":"Leia","password":"example"}')
        cookie = headers["Set-Cookie"].split(";", 1)[0]
        self.load_image.side_effect = OSError
        name = "Книга 1.png"
        status, _, body = self.request("GET", "/images/" + quote(name), Cookie=cookie)
        self.assertEqual(status, 503)
        self.assertTrue(body["error"])
        self.load_image.assert_called_once_with(name)
