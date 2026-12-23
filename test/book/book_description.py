import unittest

from book import BookDescription


class BookDescriptionTest(unittest.TestCase):
    def test_id_and_title_are_read_only(self):
        book = BookDescription(id=1, seller_id=0, title="Война и мир")
        with self.assertRaises(AttributeError):
            book.id = 2
        with self.assertRaises(AttributeError):
            book.title = "Анна Каренина"
