import unittest
from unittest.mock import patch

from book import BookDescription
from book.sqlite_book_storage import SQLiteBookStorage
from database.book_record import BookRecord
from database.review_record import ReviewRecord


class SQLiteBookStorageTest(unittest.TestCase):
    def setUp(self):
        reviews = patch("database.reviews.for_books", return_value=[])
        self.for_books = reviews.start()
        self.addCleanup(reviews.stop)
        with patch("database.books.initialize"), patch("database.reviews.initialize"):
            self.storage = SQLiteBookStorage()
        self.book = BookDescription(7, 42, "Title", "Author", "Category", "cover.png", 9, 17)
        self.record = BookRecord(7, 42, "Title", "Author", "Category", "cover.png", 9, 17)

    def check_fields(self, book):
        self.assertEqual(
            (book.id, book.seller_id, book.title, book.author, book.category,
             book.cover_file_name, book.catalog_id, book.actual_offer_id),
            (7, 42, "Title", "Author", "Category", "cover.png", 9, 17),
        )

    @patch("database.books.find")
    def test_find_maps_records_to_descriptions(self, find):
        find.return_value = [self.record]
        book, = self.storage.find("Title")
        self.check_fields(book)
        find.assert_called_once_with("Title")

    @patch("database.books.get_book_description")
    def test_get_book_description_maps_record_by_id(self, get):
        get.return_value = self.record
        self.check_fields(self.storage.get_book_description(7))
        get.assert_called_once_with(7)

    @patch("database.books.save")
    def test_save_maps_description_to_record(self, save):
        self.storage.save(self.book)
        save.assert_called_once_with(self.record)

    @patch("database.books.save")
    @patch("database.books.get_book_description")
    def test_save_lazy_description_loads_once_and_preserves_all_fields(self, get, save):
        get.return_value = self.record
        self.storage.save(BookDescription(7, storage=self.storage))
        get.assert_called_once_with(7)
        save.assert_called_once_with(self.record)

    @patch("database.books.find")
    def test_find_batches_reviews_without_text_and_groups_them_by_book(self, find):
        find.return_value = [self.record, BookRecord(8, 42, "Other", None, None, None, None, None)]
        self.for_books.return_value = [ReviewRecord(3, 8, None, 4, None)]
        first, second = self.storage.find("Title")
        self.for_books.assert_called_once_with([7, 8], include_text=False)
        self.assertEqual((first.get_reviews(), [r.rating for r in second.get_reviews()]), ((), [4]))

    @patch("database.books.get_book_description")
    def test_details_load_review_text_with_book(self, get):
        get.return_value = self.record
        self.for_books.return_value = [ReviewRecord(3, 7, "Полный текст", 5, 9)]
        review, = self.storage.get_book_description(7).get_reviews()
        self.for_books.assert_called_once_with([7], include_text=True)
        self.assertEqual(review.text, "Полный текст")
