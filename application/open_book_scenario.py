from application.i_application_subscriber import IApplicationSubscriber
from application.i_scenario import IScenario
from book import BookDescription, IBookStorage
from order import IOfferStorage, Offer


class OpenBookScenario(IScenario):
    def __init__(
        self, books: IBookStorage, offers: IOfferStorage, parameters: list[str], subscriber: IApplicationSubscriber
    ):
        if len(parameters) != 1 or not parameters[0].isdecimal():
            raise ValueError("Expected one book ID")
        self._id = int(parameters[0])
        if not 0 < self._id < 2**63:
            raise ValueError("Invalid book ID")
        self._books = books
        self._offers = offers
        self._subscriber = subscriber

    def run(self) -> None:
        book = self._books.get_book_description(self._id)
        offer = self._current_offer(book)
        self._subscriber.on_book_opened(offer if offer is not None else book)

    def _current_offer(self, book: BookDescription) -> Offer | None:
        if book.actual_offer_id is None:
            return None
        try:
            offer = self._offers.get_offer(book.actual_offer_id)
        except KeyError as error:
            raise ValueError("Actual offer is missing") from error
        if not offer.is_actual or offer.book_description is None or offer.book_description.id != book.id:
            raise ValueError("Book references an invalid actual offer")
        return Offer(offer.id, book, offer.price, offer.is_actual, offer.get_amount())
