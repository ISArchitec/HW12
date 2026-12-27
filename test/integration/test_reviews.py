import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from book.sqlite_book_storage import SQLiteBookStorage
from book.sqlite_review_storage import SQLiteReviewStorage
from database import books
from database.book_record import BookRecord


class ReviewStorageTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "books.sqlite3"
        environment = patch.dict(os.environ, DB_PATH=str(self.path))
        environment.start()
        self.addCleanup(environment.stop)

    def test_existing_books_keep_custom_data_when_reviews_and_sample_covers_are_added(self):
        books.initialize()
        books.save(BookRecord(1, 0, "Война и мир", "Автор", "История", None, 18, 19))
        books.save(BookRecord(2, 0, "Анна Каренина", None, None, "mine.png", None, None))
        books.save(BookRecord(3, 0, "Другой роман", None, None, None, None, None))
        books.save(BookRecord(4, 42, "Капитанская дочка", None, None, None, None, None))
        for _ in range(2):
            storage = SQLiteBookStorage()
            war = storage.get_book_description(1)
            self.assertEqual((war.cover_file_name, war.author, war.category, war.catalog_id, war.actual_offer_id),
                             ("war-and-peace.svg", "Автор", "История", 18, 19))
            self.assertCountEqual([review.rating for review in war.get_reviews()], [4, 5])
            self.assertEqual(storage.get_book_description(2).cover_file_name, "mine.png")
            self.assertIsNone(storage.get_book_description(3).cover_file_name)
            self.assertIsNone(storage.get_book_description(4).cover_file_name)

    def test_search_details_and_single_lookup_exclude_unpublished_or_incomplete_reviews(self):
        storage = SQLiteBookStorage()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executemany(
                "INSERT INTO reviews(id, book_description_id, text, rating, moderation_status) VALUES (?, 2, ?, ?, ?)",
                [
                    (11, "Полный текст", 5, "Accepted"), (12, "Скрытый", 1, "New"),
                    (13, "Отклонён", 1, "Declined"), (14, " \t", 1, "Accepted"),
                    (15, None, 1, "Accepted"), (16, "Нет оценки", None, "Accepted"),
                    (17, "Ошибка", 6, "Accepted"), (18, "Дробная", 2.5, "Accepted"),
                    (19, "\u2003", 1, "Accepted"),
                ],
            )
        book, = storage.find("Каренина")
        self.assertEqual([(r.id, r.rating) for r in book.get_reviews()], [(11, 5)])
        self.assertEqual(book.get_reviews()[0].text, "Полный текст")
        reopened = SQLiteBookStorage().get_book_description(2)
        self.assertEqual([(r.id, r.text) for r in reopened.get_reviews()], [(11, "Полный текст")])
        reviews = SQLiteReviewStorage()
        for review_id in range(12, 20):
            with self.subTest(review_id=review_id), self.assertRaises(KeyError):
                reviews.get_review(review_id)
