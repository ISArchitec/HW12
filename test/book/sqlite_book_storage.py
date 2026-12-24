import unittest
from unittest.mock import patch

from book import BookDescription
from book.sqlite_book_storage import SQLiteBookStorage
from database.book_record import BookRecord


class SQLiteBookStorageTest(unittest.TestCase):
    def setUp(self):
        with patch("database.books.initialize"):
            self.storage = SQLiteBookStorage()
        self.book = BookDescription(7, 42, "Title", "Author", "Category", "cover.png", 9, 17)
        self.record = BookRecord(7, 42, "Title", "Author", "Category", "cover.png", 9, 17)

    @patch("database.books.find")
    def test_find_maps_records_to_descriptions(self, find):
        find.return_value = [self.record]
        self.assertEqual(list(self.storage.find("Title")), [self.book])
        find.assert_called_once_with("Title")

    @patch("database.books.get_book_description")
    def test_get_book_description_maps_record_by_id(self, get):
        get.return_value = self.record
        self.assertEqual(self.storage.get_book_description(7), self.book)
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
