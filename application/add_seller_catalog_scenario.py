from application.i_scenario import IScenario
from catalog import ICatalogStorage, Seller


class AddSellerCatalogScenario(IScenario):
    def __init__(
        self, catalogs: ICatalogStorage, parameters: list[str],
    ):
        if len(parameters) != 2 or len(parameters[0]) > 19 or not parameters[0].isdecimal():
            raise ValueError("Expected a seller ID and a catalog name")
        seller_id = int(parameters[0])
        if not 0 < seller_id < 2**63:
            raise ValueError("Invalid seller ID")
        name = parameters[1]
        if not name.strip():
            raise ValueError("A catalog requires a name")
        self._seller_id = seller_id
        self._name = name
        self._catalogs = catalogs

    def run(self) -> str:
        seller = Seller(self._seller_id, storage=self._catalogs)
        catalog = seller.create_catalog_with_name(self._name)
        return f"Каталог создан с идентификатором {catalog.id}."
