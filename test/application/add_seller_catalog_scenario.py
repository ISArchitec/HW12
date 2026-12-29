import unittest
from unittest.mock import Mock

from application.add_seller_catalog_scenario import AddSellerCatalogScenario
from catalog import Seller


class AddSellerCatalogScenarioTest(unittest.TestCase):
    def setUp(self):
        self.catalogs = Mock()
        self.catalogs.save_catalog.return_value = None

    def scenario(self, *parameters: str) -> AddSellerCatalogScenario:
        return AddSellerCatalogScenario(self.catalogs, list(parameters))

    def test_requires_exactly_two_parameters(self):
        for parameters in ((), ["42"], ["42", "name", "extra"]):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_seller_id(self):
        for value in ("", "-1", "0", "abc", str(2**63)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.scenario(value, "Каталог")

    def test_rejects_blank_name(self):
        with self.assertRaises(ValueError):
            self.scenario(["42", " "]).run()

    def test_creates_catalog(self):
        seller = Seller(42, storage=self.catalogs)
        self.catalogs.save_catalog.side_effect = lambda catalog: setattr(catalog, "_id", 9) or catalog.set_id(9)
        result = self.scenario("42", "Каталог").run()
        self.catalogs.save_catalog.assert_called_once()
        self.assertIn("9", result)
