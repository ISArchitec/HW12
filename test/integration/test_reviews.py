import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

from account.sqlite_user_storage import SQLiteUserStorage
from book import IReviewStorage, ModerationStatus
from book.sqlite_book_storage import SQLiteBookStorage
from book.sqlite_review_storage import SQLiteReviewStorage
from book.sqlite_wish_list_storage import SQLiteWishListStorage
from database import books, reviews as review_records
from database.book_record import BookRecord
from order.sqlite_cart_storage import SQLiteCartStorage
from order.sqlite_offer_storage import SQLiteOfferStorage
from support.sqlite_support_request_storage import SQLiteSupportRequestStorage
from web_service.application_subscriber import ApplicationSubscriber
from web_service.bootstrap import scenario_factory_builder


def build_user_storage(reviews):
    books = SQLiteBookStorage(reviews)
    wish_lists = SQLiteWishListStorage(books)
    offers = SQLiteOfferStorage(books)
    return SQLiteUserStorage(
        reviews, wish_lists, SQLiteSupportRequestStorage(), SQLiteCartStorage(offers),
    )


class ReviewStorageTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "books.sqlite3"
        environment = patch.dict(os.environ, HW12_SEED_DEMO_DATA="1", DB_PATH=str(self.path))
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

    def test_public_book_views_exclude_unpublished_reviews_but_storage_keeps_their_status(self):
        storage = SQLiteBookStorage()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executemany(
                "INSERT INTO reviews(id, book_description_id, text, rating, moderation_status) VALUES (?, 2, ?, ?, ?)",
                [
                    (11, "Полный текст", 5, "Accepted"), (12, "Скрытый", 1, "New"),
                    (13, "Отклонён", 1, "Declined"),
                ],
            )
        book, = storage.find("Каренина")
        self.assertEqual([(r.id, r.rating) for r in book.get_reviews()], [(11, 5)])
        self.assertEqual(book.get_reviews()[0].text, "Полный текст")
        reopened = SQLiteBookStorage().get_book_description(2)
        self.assertEqual([(r.id, r.text) for r in reopened.get_reviews()], [(11, "Полный текст")])
        reviews = SQLiteReviewStorage()
        self.assertEqual(reviews.get_review(12).get_moderation_status(), ModerationStatus.NEW)
        self.assertEqual(reviews.get_review(13).get_moderation_status(), ModerationStatus.DECLINED)

    def test_incomplete_accepted_review_raises_on_each_read_path(self):
        storage = SQLiteBookStorage()
        reviews = SQLiteReviewStorage()
        for text, rating in ((" \t", 1), ("\u2003", 1), (None, 1), ("Текст", None), ("Текст", 6), ("Текст", 2.5)):
            with self.subTest(text=text, rating=rating):
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute(
                        "INSERT OR REPLACE INTO reviews(id, book_description_id, text, rating, moderation_status) "
                        "VALUES (11, 2, ?, ?, 'Accepted')", (text, rating),
                    )
                with self.assertRaises(ValueError):
                    list(storage.find("Каренина"))
                with self.assertRaises(ValueError):
                    storage.get_book_description(2)
                with self.assertRaises(ValueError):
                    reviews.get_review(11)

    def test_user_history_survives_reload_and_is_not_inherited_by_reused_account_name(self):
        reviews = SQLiteReviewStorage()
        users = build_user_storage(reviews)
        book = SQLiteBookStorage(reviews).get_book_description(2)
        author = users.create_user("Лея", "hash")
        self.assertTrue(author.add_review("Текст", 1, book))
        saved, = author.get_reviews()
        self.assertEqual(saved.id, 0)
        reviews.save(saved)
        self.assertGreater(saved.id, 0)
        reloaded = users.get_user("Лея", "hash")
        review, = reloaded.get_reviews()
        self.assertEqual((review.id, review.text, review.rating, review.get_moderation_status()),
                         (saved.id, "Текст", 1, ModerationStatus.NEW))
        reloaded.remove()
        replacement = users.create_user("Лея", "hash")
        self.assertEqual(tuple(replacement.get_reviews()), ())
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT text, user_id FROM reviews WHERE id = ?", (saved.id,)).fetchone()
        self.assertEqual(row, ("Текст", None))

    def test_scenario_preserves_review_authorship_when_user_is_reloaded_by_id(self):
        factory = scenario_factory_builder()(ApplicationSubscriber())
        factory.create("register", ["Хан", "first"]).run()
        factory.create("register", ["Лея", "second"]).run()
        with closing(sqlite3.connect(self.path)) as db:
            user_id, stored_hash = db.execute(
                "SELECT id, password_hash FROM users WHERE name = ?", ("Лея",)
            ).fetchone()
        factory.create("add_review", [str(user_id), "2", "Текст", "5"]).run()
        users = build_user_storage(SQLiteReviewStorage())
        author = users.get_user_by_id(user_id)
        self.assertEqual((author.id, author.name, author.password_hash), (user_id, "Лея", stored_hash))
        review, = author.get_reviews()
        self.assertGreater(review.id, 0)
        self.assertEqual((review.user_id, review.text, review.rating), (user_id, "Текст", 5))
        self.assertEqual(review.get_moderation_status(), ModerationStatus.NEW)

    def test_user_history_preserves_integer_and_null_ratings_but_rejects_real(self):
        review_records.initialize()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executemany(
                "INSERT INTO reviews(id, book_description_id, user_id, rating) VALUES (?, 2, ?, ?)",
                [(11, 42, 4), (12, 42, None), (13, 43, 2.5)],
            )
        history = review_records.for_user(42)
        self.assertEqual(history, [11, 12])
        self.assertEqual([review_records.get_review(i).rating for i in history], [4, None])
        with self.assertRaises(ValueError):
            review_records.get_review(13)

    def test_user_storage_initializes_empty_history_on_fresh_database_with_mock_review_storage(self):
        reviews = Mock(spec=IReviewStorage)
        users = build_user_storage(reviews)
        created = users.create_user("Лея", "hash")
        reloaded = users.get_user_by_id(created.id)
        self.assertEqual((reloaded.id, reloaded.name, reloaded.get_reviews()), (created.id, "Лея", ()))
        reviews.get_review.assert_not_called()

    def test_delete_rechecks_owner_and_moderation_status_after_loading(self):
        storage = SQLiteReviewStorage()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executemany(
                "INSERT INTO reviews(id, book_description_id, user_id, text, rating) VALUES (?, 2, 42, 'Текст', 5)",
                [(11,), (12,)],
            )
        previous_owner = storage.get_review(11)
        pending = storage.get_review(12)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE reviews SET user_id = 43 WHERE id = 11")
            db.execute("UPDATE reviews SET moderation_status = 'Accepted' WHERE id = 12")
        for review in (previous_owner, pending):
            with self.subTest(review_id=review.id), self.assertRaises(PermissionError):
                storage.delete(review)
        self.assertEqual(storage.get_review(11).user_id, 43)
        self.assertEqual(storage.get_review(12).get_moderation_status(), ModerationStatus.ACCEPTED)

    def test_upgraded_database_does_not_reuse_deleted_highest_review_id_after_reopening_storage(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE reviews (
                    id INTEGER PRIMARY KEY, book_description_id INTEGER NOT NULL, text TEXT, rating INTEGER,
                    user_id INTEGER, moderation_status TEXT NOT NULL DEFAULT 'New', decline_reason TEXT
                )
            """)
            db.execute("""
                INSERT INTO reviews(id, book_description_id, text, rating, user_id)
                VALUES (101, 2, 'Первый', 4, 1)
            """)
        storage = SQLiteReviewStorage()
        first = storage.get_review(101)
        storage.delete(first)
        reopened = SQLiteReviewStorage()
        users = build_user_storage(reopened)
        author = users.create_user("Лея", "hash")
        self.assertEqual(author.id, first.user_id)
        book = SQLiteBookStorage(reopened).get_book_description(2)
        author.add_review("Следующий", 5, book)
        second, = author.get_reviews()
        reopened.save(second)
        self.assertGreater(second.id, first.id)
        with self.assertRaises(KeyError):
            reopened.delete(first)
        self.assertEqual(reopened.get_review(second.id).text, "Следующий")
