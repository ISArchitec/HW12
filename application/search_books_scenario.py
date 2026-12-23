from application.i_application_subscriber import IApplicationSubscriber
from application.i_scenario import IScenario
from book import IBookStorage


class SearchBooksScenario(IScenario):
    def __init__(self, books: IBookStorage, parameters: list[str], subscriber: IApplicationSubscriber):
        if len(parameters) != 1 or not parameters[0].strip():
            raise ValueError("Expected a nonblank search query")
        self._name = parameters[0].strip()
        self._books = books
        self._subscriber = subscriber

    def run(self) -> None:
        self._subscriber.on_books_found(self._books.find(self._name))
