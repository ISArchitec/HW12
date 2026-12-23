import unittest
from unittest.mock import Mock

from application import IApplicationSubscriber
from application.search_books_scenario import SearchBooksScenario
from book import BookDescription, IBookStorage


class SearchBooksScenarioTest(unittest.TestCase):
    def setUp(self):
        self.books = Mock(spec=IBookStorage)
        self.subscriber = Mock(spec=IApplicationSubscriber)

    def test_requires_one_nonblank_query(self):
        for parameters in ([], [""], [" \t"], ["Толстой", "Роман"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                SearchBooksScenario(self.books, parameters, self.subscriber)

    def test_run_trims_query_and_forwards_iterator_to_subscriber(self):
        matches = iter([BookDescription(2, 0), BookDescription(1, 0)])
        self.books.find.return_value = matches
        scenario = SearchBooksScenario(self.books, [" Толстой "], self.subscriber)
        scenario.run()
        self.books.find.assert_called_once_with("Толстой")
        self.subscriber.on_books_found.assert_called_once_with(matches)

    def test_no_matches_still_notifies_subscriber(self):
        self.books.find.return_value = []
        scenario = SearchBooksScenario(self.books, ["unknown"], self.subscriber)
        self.assertIsNone(scenario.run())
        self.subscriber.on_books_found.assert_called_once_with([])
