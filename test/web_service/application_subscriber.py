import json
import unittest
from decimal import Decimal
from unittest.mock import Mock

from book import BookDescription, IBookStorage, IReviewStorage, ModerationStatus, Review
from book.i_wish_list_storage import IWishListStorage
from book.wish_list import WishList
from order import Offer
from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest
from web_service.application_subscriber import ApplicationSubscriber
from web_service.book_details_response import BookDetailsResponse


class ApplicationSubscriberTest(unittest.TestCase):
    def test_wish_lists_start_as_an_empty_response(self):
        subscriber = ApplicationSubscriber()
        self.assertEqual(json.loads(subscriber.wish_lists_response.to_json()), {"wish_lists": []})

    def test_wish_lists_keep_exact_names_and_book_order_without_internal_fields(self):
        storage = Mock(spec=IWishListStorage)
        subscriber = ApplicationSubscriber()
        first = WishList(" Позже ", 42, storage=storage, books=(
            BookDescription(7, 9, "Ёжик", None, "Сказка", None, catalog_id=6),
            BookDescription(3, 8, "Мир", "Автор", None, "cover.svg"),
        ))
        second = WishList("Читаю", 42, storage=storage)
        subscriber.on_wish_lists_found(iter((first, second)))
        self.assertEqual(json.loads(subscriber.wish_lists_response.to_json()), {"wish_lists": [
            {"name": " Позже ", "books": [
                {"id": 7, "title": "Ёжик", "author": None, "category": "Сказка", "cover_file_name": None},
                {"id": 3, "title": "Мир", "author": "Автор", "category": None, "cover_file_name": "cover.svg"},
            ]},
            {"name": "Читаю", "books": []},
        ]})

    def test_empty_wish_list_result_replaces_previous_response(self):
        storage = Mock(spec=IWishListStorage)
        subscriber = ApplicationSubscriber()
        subscriber.on_wish_lists_found([WishList("Позже", 42, storage=storage)])
        subscriber.on_wish_lists_found(iter(()))
        self.assertEqual(json.loads(subscriber.wish_lists_response.to_json()), {"wish_lists": []})

    def test_wish_list_books_are_loaded_once_when_response_is_built(self):
        storage = Mock(spec=IWishListStorage)
        storage.get_wish_list.return_value = WishList(
            "Позже", 42, storage=storage, books=(BookDescription(7, 0, "Книга"),),
        )
        reference = WishList("Позже", 42, storage=storage, books=None)
        subscriber = ApplicationSubscriber()
        subscriber.on_wish_lists_found([reference])
        self.assertEqual(subscriber.wish_lists_response.wish_lists[0]["books"][0]["id"], 7)
        storage.get_wish_list.assert_called_once_with(42, "Позже")

    def test_book_preview_is_loaded_once_from_injected_book_storage(self):
        book_storage = Mock(spec=IBookStorage)
        book_storage.get_book_description.return_value = BookDescription(7, 0, "Книга", "Автор", "Роман", "cover.svg")
        wish_list = WishList(
            "Позже", 42, storage=Mock(spec=IWishListStorage), books=(BookDescription(7, storage=book_storage),),
        )
        subscriber = ApplicationSubscriber()
        subscriber.on_wish_lists_found([wish_list])
        self.assertEqual(subscriber.wish_lists_response.wish_lists[0]["books"][0], {
            "id": 7, "title": "Книга", "author": "Автор", "category": "Роман", "cover_file_name": "cover.svg",
        })
        book_storage.get_book_description.assert_called_once_with(7)

    def test_response_contains_only_search_fields(self):
        subscriber = ApplicationSubscriber()
        book = BookDescription(7, 42, "Мир", "Автор", "Роман", "cover.png", 9, 17)
        subscriber.on_books_found(iter([book]))
        expected = {"id": 7, "title": "Мир", "author": "Автор", "category": "Роман",
                    "cover_file_name": "cover.png", "rating": None}
        self.assertEqual(json.loads(subscriber.book_search_response.to_json()), {"books": [expected]})

    def test_empty_result_replaces_previous_books(self):
        subscriber = ApplicationSubscriber()
        subscriber.on_books_found([BookDescription(7, 42)])
        self.assertEqual(len(subscriber.book_search_response.books), 1)
        subscriber.on_books_found(iter(()))
        self.assertEqual(subscriber.book_search_response.books, ())

    def test_opening_book_without_offer_returns_details_without_price(self):
        subscriber = ApplicationSubscriber()
        subscriber.on_book_opened(BookDescription(7, 42, "Мир", "Автор", "Роман", "cover.png"))
        expected = BookDetailsResponse(7, "Мир", "Автор", "Роман", "cover.png", None, False, ())
        self.assertEqual(subscriber.book_details_response, expected)

    def test_opening_offer_returns_book_details_with_fixed_point_price(self):
        subscriber = ApplicationSubscriber()
        book = BookDescription(7, 42, "Мир", "Автор", "Роман", "cover.png", actual_offer_id=17)
        for price, text in ((Decimal("19.90"), "19.90"), (Decimal("1E+3"), "1000"), (Decimal("0.00"), "0.00")):
            with self.subTest(price=price):
                subscriber.on_book_opened(Offer(17, book, price, True))
                expected = BookDetailsResponse(7, "Мир", "Автор", "Роман", "cover.png", text, True, ())
                self.assertEqual(subscriber.book_details_response, expected)

    def test_search_rounds_only_accepted_ratings(self):
        reviews = [
            Review(i, "Текст", rating, moderation_status=ModerationStatus.ACCEPTED)
            for i, rating in enumerate((4, 5, 5), start=1)
        ]
        reviews.append(Review(4, "Скрытый", 1, None, ModerationStatus.NEW))
        subscriber = ApplicationSubscriber()
        subscriber.on_books_found([BookDescription(7, 42, reviews=reviews)])
        self.assertEqual(subscriber.book_search_response.books[0]["rating"], 4.7)

    def test_details_show_only_complete_accepted_reviews_without_author_id(self):
        reviews = [
            Review(1, "Текст", 5, 42, ModerationStatus.ACCEPTED),
            Review(2, "Скрытый", 1, 42, ModerationStatus.NEW),
            Review(3, "Отклонён", 2, 42, ModerationStatus.DECLINED),
        ]
        subscriber = ApplicationSubscriber()
        subscriber.on_book_opened(BookDescription(7, 42, reviews=reviews))
        self.assertEqual(subscriber.book_details_response.reviews, ({"id": 1, "text": "Текст", "rating": 5},))

    def test_search_rounds_average_of_4_25_up_to_4_3(self):
        reviews = [
            Review(i, "Текст", rating, moderation_status=ModerationStatus.ACCEPTED)
            for i, rating in enumerate((4, 4, 4, 5), start=1)
        ]
        subscriber = ApplicationSubscriber()
        subscriber.on_books_found([BookDescription(7, 42, reviews=reviews)])
        self.assertEqual(subscriber.book_search_response.books[0]["rating"], 4.3)

    def test_own_reviews_load_pending_review_once_without_exposing_author(self):
        storage = Mock(spec=IReviewStorage)
        storage.get_review.return_value = Review(9, "Отзыв", 5, 17, ModerationStatus.NEW, book_description_id=42)
        subscriber = ApplicationSubscriber()
        subscriber.on_own_reviews_found([Review(9, storage=storage)])
        self.assertEqual(subscriber.own_reviews_response.reviews, (
            {"id": 9, "text": "Отзыв", "rating": 5, "moderation_status": "New", "book_description_id": 42},
        ))
        storage.get_review.assert_called_once_with(9)

    def test_own_reviews_json_keeps_order_and_only_public_fields(self):
        reviews = [
            Review(13, "Первый", 2, 17, ModerationStatus.DECLINED, book_description_id=8),
            Review(11, "Второй", 5, 17, ModerationStatus.ACCEPTED, book_description_id=7),
        ]
        subscriber = ApplicationSubscriber()
        subscriber.on_own_reviews_found(reviews)
        self.assertEqual(json.loads(subscriber.own_reviews_response.to_json()), {"reviews": [
            {"id": 13, "text": "Первый", "rating": 2, "moderation_status": "Declined", "book_description_id": 8},
            {"id": 11, "text": "Второй", "rating": 5, "moderation_status": "Accepted", "book_description_id": 7},
        ]})

    def test_own_review_without_book_reference_has_null_book_id(self):
        subscriber = ApplicationSubscriber()
        subscriber.on_own_reviews_found([Review(9, "Черновик", 3, 17, ModerationStatus.NEW)])
        self.assertEqual(subscriber.own_reviews_response.reviews, ({
            "id": 9, "text": "Черновик", "rating": 3,
            "moderation_status": "New", "book_description_id": None,
        },))

    def test_own_reviews_reject_missing_moderation_status(self):
        with self.assertRaises(ValueError):
            ApplicationSubscriber().on_own_reviews_found([Review(9, "Отзыв", 5, 17)])

    def test_support_requests_start_as_an_empty_response(self):
        subscriber = ApplicationSubscriber()
        self.assertEqual(json.loads(subscriber.support_requests_response.to_json()), {"support_requests": []})

    def test_support_requests_keep_order_and_expose_only_id_text_and_answer(self):
        subscriber = ApplicationSubscriber()
        subscriber.on_support_requests_found(iter((
            SupportRequest(9, "Первый", 42),
            SupportRequest(3, "Второй", 42, "Готово"),
        )))
        self.assertEqual(json.loads(subscriber.support_requests_response.to_json()), {
            "support_requests": [
                {"id": 9, "text": "Первый", "answer": None},
                {"id": 3, "text": "Второй", "answer": "Готово"},
            ],
        })

    def test_support_request_reference_is_loaded_once_when_response_is_built(self):
        storage = Mock(spec=ISupportRequestStorage)
        storage.get_support_request.return_value = SupportRequest(9, "Вопрос", 42, "Ответ")
        subscriber = ApplicationSubscriber()
        subscriber.on_support_requests_found([SupportRequest(9, storage=storage)])
        self.assertEqual(subscriber.support_requests_response.support_requests, (
            {"id": 9, "text": "Вопрос", "answer": "Ответ"},
        ))
        storage.get_support_request.assert_called_once_with(9)

    def test_empty_support_request_result_replaces_previous_response(self):
        subscriber = ApplicationSubscriber()
        subscriber.on_support_requests_found([SupportRequest(9, "Вопрос", 42)])
        subscriber.on_support_requests_found(iter(()))
        self.assertEqual(json.loads(subscriber.support_requests_response.to_json()), {"support_requests": []})

    def test_support_requests_reject_unsaved_request_id(self):
        with self.assertRaises(ValueError):
            ApplicationSubscriber().on_support_requests_found([SupportRequest(0, "Вопрос", 42)])

    def test_support_requests_reject_saved_request_without_text(self):
        with self.assertRaises(ValueError):
            ApplicationSubscriber().on_support_requests_found([SupportRequest(9)])

    def test_support_request_loading_error_is_propagated(self):
        storage = Mock(spec=ISupportRequestStorage)
        storage.get_support_request.side_effect = OSError("offline")
        with self.assertRaises(OSError):
            ApplicationSubscriber().on_support_requests_found([SupportRequest(9, storage=storage)])
        storage.get_support_request.assert_called_once_with(9)
