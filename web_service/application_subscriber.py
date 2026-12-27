from collections.abc import Iterable
from decimal import Decimal, ROUND_HALF_UP

from application import IApplicationSubscriber
from book import BookDescription, ModerationStatus, Review
from book.wish_list import WishList
from order import Offer
from support.support_request import SupportRequest
from web_service.book_details_response import BookDetailsResponse
from web_service.book_search_response import BookSearchResponse
from web_service.own_reviews_response import OwnReviewsResponse
from web_service.support_requests_response import SupportRequestsResponse
from web_service.wish_lists_response import WishListsResponse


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
        self._own_reviews_response = OwnReviewsResponse(())
        self._wish_lists_response = WishListsResponse(())
        self._support_requests_response = SupportRequestsResponse(())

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
    def own_reviews_response(self) -> OwnReviewsResponse:
        return self._own_reviews_response

    def on_own_reviews_found(self, reviews: Iterable[Review]) -> None:
        result = []
        for review in reviews:
            status = review.get_moderation_status()
            if status is None:
                raise ValueError("A saved review requires a moderation status")
            result.append({
                "id": review.id, "text": review.text, "rating": review.rating,
                "book_description_id": review.book_description_id, "moderation_status": status.value,
            })
        self._own_reviews_response = OwnReviewsResponse(tuple(result))

    @property
    def wish_lists_response(self) -> WishListsResponse:
        return self._wish_lists_response

    def on_wish_lists_found(self, wish_lists: Iterable[WishList]) -> None:
        self._wish_lists_response = WishListsResponse(tuple(
            {
                "name": wish_list.name,
                "books": tuple(
                    {
                        "id": book.id, "title": book.title, "author": book.author,
                        "category": book.category, "cover_file_name": book.cover_file_name,
                    }
                    for book in wish_list.get_books()
                ),
            }
            for wish_list in wish_lists
        ))

    @property
    def support_requests_response(self) -> SupportRequestsResponse:
        return self._support_requests_response

    def on_support_requests_found(self, requests: Iterable[SupportRequest]) -> None:
        result = []
        for request in requests:
            if request.id <= 0:
                raise ValueError("A saved support request requires a positive ID")
            text = request.text
            if text is None or not text.strip():
                raise ValueError("A saved support request requires text")
            result.append({"id": request.id, "text": text, "answer": request.get_answer()})
        self._support_requests_response = SupportRequestsResponse(tuple(result))

    @property
    def book_details_response(self) -> BookDetailsResponse:
        if self._book_details_response is None:
            raise RuntimeError("No book has been opened")
        return self._book_details_response

    def on_book_opened(self, item: Offer | BookDescription) -> None:
        price = None
        has_offer = isinstance(item, Offer)
        if has_offer:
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
        )
        self._book_details_response = BookDetailsResponse(
            book.id, book.title, book.author, book.category, book.cover_file_name, price,
            has_offer=has_offer, reviews=reviews,
        )
