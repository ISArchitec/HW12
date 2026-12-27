import unittest
from decimal import Decimal
from unittest.mock import Mock, patch

from book import BookDescription, IBookStorage
from database.offer_record import OfferRecord
from order import Offer
from order.sqlite_offer_storage import SQLiteOfferStorage


class SQLiteOfferStorageTest(unittest.TestCase):
    def setUp(self):
        self.books = Mock(spec=IBookStorage)
        self.book = BookDescription(7, 42)
        self.books.get_book_description.return_value = self.book
        with patch("database.offers.initialize"):
            self.storage = SQLiteOfferStorage(self.books)

    @patch("database.offers.get_offer")
    def test_get_offer_reads_book_id_and_decimal_price_without_loading_book(self, get):
        get.return_value = OfferRecord(17, 7, "799.90", True, 5)
        offer = self.storage.get_offer(17)
        self.assertEqual(
            (offer.id, offer.book_description.id, offer.price, offer.is_actual, offer.get_amount()),
            (17, 7, Decimal("799.90"), True, 5),
        )
        self.books.get_book_description.assert_not_called()

    @patch("database.offers.get_offer")
    def test_reading_book_fields_loads_description_once(self, get):
        get.return_value = OfferRecord(17, 7, "799.90", True, 5)
        book = self.storage.get_offer(17).book_description
        self.assertEqual((book.seller_id, book.title), (42, None))
        self.books.get_book_description.assert_called_once_with(7)

    @patch("database.offers.save")
    @patch("database.offers.get_offer")
    def test_saving_loaded_offer_does_not_fetch_book(self, get, save):
        get.return_value = OfferRecord(17, 7, "799.90", True, 5)
        self.storage.save(self.storage.get_offer(17))
        save.assert_called_once_with(get.return_value)
        self.books.get_book_description.assert_not_called()

    @patch("database.offers.get_offer")
    def test_missing_book_reference_skips_lookup(self, get):
        get.return_value = OfferRecord(17, None, None, None, 0)
        offer = self.storage.get_offer(17)
        self.books.get_book_description.assert_not_called()
        self.assertEqual((offer.book_description, offer.price, offer.is_actual), (None, None, None))

    @patch("database.offers.save")
    def test_save_uses_book_id_and_preserves_decimal_precision(self, save):
        self.storage.save(Offer(17, self.book, Decimal("799.90"), True, 5))
        save.assert_called_once_with(OfferRecord(17, 7, "799.90", True, 5))

    @patch("database.offers.save")
    @patch("database.offers.get_offer")
    def test_legacy_offer_without_price_is_inactive_without_rewriting_it(self, get, save):
        get.return_value = OfferRecord(17, 7, None, True, 5)
        offer = self.storage.get_offer(17)
        self.assertIs(offer.is_actual, False)
        save.assert_not_called()
