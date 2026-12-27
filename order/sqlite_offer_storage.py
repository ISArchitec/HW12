from decimal import Decimal, InvalidOperation

from book import BookDescription, IBookStorage
from database import offers
from database.offer_record import OfferRecord
from order.i_offer_storage import IOfferStorage
from order.offer import Offer, _valid_price


class SQLiteOfferStorage(IOfferStorage):
    def __init__(self, books: IBookStorage):
        self._books = books
        offers.initialize()

    def get_offer(self, id: int) -> Offer:
        record = offers.get_offer(id)
        book = None
        if record.book_description_id is not None:
            book = BookDescription(record.book_description_id, storage=self._books)
        try:
            price = Decimal(record.price) if record.price is not None else None
        except InvalidOperation:
            price = None
        is_actual = record.is_actual
        if is_actual and not _valid_price(price):
            is_actual = False
        return Offer(record.id, book, price, is_actual, record.amount)

    def save(self, offer: Offer) -> None:
        offers.save(OfferRecord(
            id=offer.id,
            book_description_id=offer.book_description.id if offer.book_description is not None else None,
            price=str(offer.price) if offer.price is not None else None,
            is_actual=offer.is_actual,
            amount=offer.get_amount(),
        ))
