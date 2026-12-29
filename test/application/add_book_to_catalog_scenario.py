import unittest
from unittest.mock import Mock

from application.add_book_to_catalog_scenario import AddBookToCatalogScenario
from book import BookDescription, IBookStorage
from catalog import ICatalogStorage


class AddBookToCatalogScenarioTest(unittest.TestCase):
    def setUp(self):
        self.catalogs = Mock(spec=ICatalogStorage)
        self.books = Mock(spec=IBookStorage)
        self.catalog = __import__("catalog.catalog", fromlist=["Catalog"]).Catalog(5, 42, "Каталог", storage=self.catalogs)
        self.catalogs.get_catalog.return_value = self.catalog

    def scenario(self, *parameters: str) -> AddBookToCatalogScenario:
        return AddBookToCatalogScenario(self.catalogs, self.books, list(parameters))

    def test_requires_exactly_two_parameters(self):
        for parameters in ((), ["5"], ["5", "7", "extra"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_ids(self):
        for index in range(2):
            for value in ("", "-1", "0", "abc", str(2**63)):
                parameters = ["5", "7"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_unknown_catalog_raises(self):
        self.catalogs.get_catalog.return_value = None
        with self.assertRaises(KeyError):
            self.scenario("5", "7").run()

    def test_adds_book_to_catalog(self):
        self.scenario("5", "7").run()
        self.catalogs.save_catalog.assert_called_once_with(self.catalog)
        self.assertIn(7, [book.id for book in self.catalog.get_books()])
