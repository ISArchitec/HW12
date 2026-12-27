from collections.abc import Iterable
from decimal import Decimal, ROUND_HALF_UP

from application import IApplicationSubscriber
from book import BookDescription, ModerationStatus
from order import Offer
from web_service.book_details_response import BookDetailsResponse
from web_service.book_search_response import BookSearchResponse


def _average_rating(book: BookDescription) -> float | None:
    ratings = [
        review.rating for review in book.get_reviews()
        if review.get_moderation_status() == ModerationStatus.ACCEPTED
    ]
    if not ratings:
        return None
    average = Decimal(sum(ratings)) / len(ratings)
    return float(average.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


class ApplicationSubscriber(IApplicationSubscriber):
    def __init__(self):
        self._book_search_response = BookSearchResponse(())
        self._book_details_response: BookDetailsResponse | None = None

    @property
    def book_search_response(self) -> BookSearchResponse:
        return self._book_search_response

    def on_books_found(self, books: Iterable[BookDescription]) -> None:
        self._book_search_response = BookSearchResponse(tuple(
            {
                "id": book.id, "title": book.title, "author": book.author, "category": book.category,
                "cover_file_name": book.cover_file_name, "rating": _average_rating(book),
            }
            for book in books
        ))

    @property
    def book_details_response(self) -> BookDetailsResponse:
        if self._book_details_response is None:
            raise RuntimeError("No book has been opened")
        return self._book_details_response

    def on_book_opened(self, item: Offer | BookDescription) -> None:
        price = None
        if isinstance(item, Offer):
            book = item.book_description
            if book is None:
                raise ValueError("An offer must reference a book to open its details")
            if item.price is None:
                raise ValueError("An active offer requires a price")
            price = format(item.price, "f")
        else:
            book = item
        reviews = tuple(
            {"id": review.id, "text": review.text, "rating": review.rating}
            for review in book.get_reviews()
            if review.get_moderation_status() == ModerationStatus.ACCEPTED
            and review.rating is not None and review.text and review.text.strip()
        )
        self._book_details_response = BookDetailsResponse(
            book.id, book.title, book.author, book.category, book.cover_file_name, price,
            has_offer=(item is not None), reviews=reviews,
        )
