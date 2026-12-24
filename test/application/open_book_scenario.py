import unittest
from decimal import Decimal
from unittest.mock import Mock

from application import IApplicationSubscriber
from application.open_book_scenario import OpenBookScenario
from book import BookDescription, IBookStorage
from order import IOfferStorage, Offer


class OpenBookScenarioTest(unittest.TestCase):
    def setUp(self):
        self.books = Mock(spec=IBookStorage)
        self.offers = Mock(spec=IOfferStorage)
        self.subscriber = Mock(spec=IApplicationSubscriber)
        self.book = BookDescription(7, 42, actual_offer_id=17)
        self.books.get_book_description.return_value = self.book
        self.scenario = OpenBookScenario(self.books, self.offers, ["7"], self.subscriber)

    def test_requires_one_valid_book_id(self):
        for parameters in ([], ["7", "8"], [""], ["abc"], ["-1"], ["0"], [str(2**63)]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                OpenBookScenario(self.books, self.offers, parameters, self.subscriber)

    def test_missing_book_is_reported_without_requesting_offer(self):
        self.books.get_book_description.side_effect = KeyError
        with self.assertRaises(KeyError):
            self.scenario.run()
        self.offers.get_offer.assert_not_called()

    def test_book_without_offer_skips_lookup(self):
        book = BookDescription(7, 42)
        self.books.get_book_description.return_value = book
        self.scenario.run()
        self.offers.get_offer.assert_not_called()
        self.subscriber.on_book_opened.assert_called_once_with(book)

    def test_missing_offer_still_opens_book(self):
        self.offers.get_offer.side_effect = KeyError
        self.scenario.run()
        self.offers.get_offer.assert_called_once_with(17)
        self.subscriber.on_book_opened.assert_called_once_with(self.book)

    def test_inactive_or_unrelated_offer_does_not_supply_price(self):
        for book, active in ((self.book, False), (self.book, None), (BookDescription(8, 42), True), (None, True)):
            with self.subTest(book=book, active=active):
                self.subscriber.reset_mock()
                self.offers.get_offer.return_value = Offer(17, book, Decimal("19.90"), active)
                self.scenario.run()
                self.subscriber.on_book_opened.assert_called_once_with(self.book)

    def test_run_loads_requested_book_and_returns_none(self):
        self.offers.get_offer.return_value = Offer(17, self.book, Decimal("19.90"), True)
        self.assertIsNone(self.scenario.run())
        self.books.get_book_description.assert_called_once_with(7)

    def test_current_offer_for_same_book_id_is_forwarded_to_subscriber(self):
        offer = Offer(17, BookDescription(7, storage=self.books), Decimal("19.90"), True, 5)
        self.offers.get_offer.return_value = offer
        self.scenario.run()
        expected = Offer(17, self.book, Decimal("19.90"), True, 5)
        self.subscriber.on_book_opened.assert_called_once_with(expected)
        self.books.get_book_description.assert_called_once_with(7)
