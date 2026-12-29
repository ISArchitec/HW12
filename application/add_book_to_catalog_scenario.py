from application.i_scenario import IScenario
from book import BookDescription, IBookStorage
from catalog import ICatalogStorage


class AddBookToCatalogScenario(IScenario):
    def __init__(
        self, catalogs: ICatalogStorage, books: IBookStorage, parameters: list[str],
    ):
        if len(parameters) != 2 or any(
            len(value) > 19 or not value.isdecimal() for value in parameters
        ):
            raise ValueError("Expected a catalog ID and a book ID")
        catalog_id, book_id = map(int, parameters)
        if not all(0 < value < 2**63 for value in (catalog_id, book_id)):
            raise ValueError("Invalid catalog ID or book ID")
        self._catalog_id = catalog_id
        self._book_id = book_id
        self._catalogs = catalogs
        self._books = books

    def run(self) -> str:
        catalog = self._catalogs.get_catalog(self._catalog_id)
        if catalog is None:
            raise KeyError(self._catalog_id)
        book = BookDescription(self._book_id, storage=self._books)
        catalog.add_book(book)
        self._catalogs.save_catalog(catalog)
        return "Описание книги добавлено в каталог."
