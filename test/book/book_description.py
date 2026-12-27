import unittest
from unittest.mock import Mock

from book import BookDescription, IBookStorage, Review


class BookDescriptionTest(unittest.TestCase):
    def test_id_and_title_are_read_only(self):
        book = BookDescription(id=1, seller_id=0, title="Война и мир")
        with self.assertRaises(AttributeError):
            book.id = 2
        with self.assertRaises(AttributeError):
            book.title = "Анна Каренина"

    def test_reading_id_does_not_load_description(self):
        books = Mock(spec=IBookStorage)
        book = BookDescription(7, storage=books)
        self.assertEqual(book.id, 7)
        books.get_book_description.assert_not_called()

    def test_first_field_loads_all_fields_once_including_nulls(self):
        fields = ("seller_id", "title", "author", "category", "cover_file_name", "catalog_id", "actual_offer_id")
        for field in fields:
            with self.subTest(field=field):
                books = Mock(spec=IBookStorage)
                books.get_book_description.return_value = BookDescription(7, 42, "Мир")
                book = BookDescription(7, storage=books)
                names = (field, *fields, field)
                expected = tuple(getattr(books.get_book_description.return_value, name) for name in names)
                self.assertEqual(tuple(getattr(book, name) for name in names), expected)
                books.get_book_description.assert_called_once_with(7)

    def test_failed_load_can_be_retried(self):
        books = Mock(spec=IBookStorage)
        books.get_book_description.side_effect = [KeyError(7), BookDescription(7, 42, "Мир")]
        book = BookDescription(7, storage=books)
        with self.assertRaises(KeyError):
            _ = book.title
        self.assertEqual(book.title, "Мир")

    def test_lazy_loading_rejects_explicit_title(self):
        books = Mock(spec=IBookStorage)
        with self.assertRaises(ValueError):
            BookDescription(7, title="Мир", storage=books)

    def test_get_reviews_loads_description_once_and_returns_tuple(self):
        books = Mock(spec=IBookStorage)
        review = Review(9, "Мир", 4)
        books.get_book_description.return_value = BookDescription(7, 42, reviews=[review])
        book = BookDescription(7, storage=books)
        self.assertEqual((book.get_reviews(), book.get_reviews()), ((review,), (review,)))
        books.get_book_description.assert_called_once_with(7)

    def test_description_without_storage_requires_seller_id(self):
        with self.assertRaises(ValueError):
            BookDescription(7)
