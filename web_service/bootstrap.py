from functools import partial
from pathlib import Path

from account.sqlite_user_storage import SQLiteUserStorage, _load_password_hash, _load_user_id, _load_user_name, _transaction
from application import ScenarioFactory
from book.sqlite_book_storage import SQLiteBookStorage, _initialize_images, _load_image
from book.sqlite_review_storage import SQLiteReviewStorage
from book.sqlite_wish_list_storage import SQLiteWishListStorage
from order.sqlite_offer_storage import SQLiteOfferStorage
from web_service.request_handler import RequestHandler


def scenario_factory_builder() -> partial[ScenarioFactory]:
    reviews = SQLiteReviewStorage()
    books = SQLiteBookStorage(reviews)
    wish_lists = SQLiteWishListStorage(books)
    users = SQLiteUserStorage(reviews, wish_lists)
    _initialize_images(Path(__file__).parent.parent / "database" / "covers")
    return partial(
        ScenarioFactory, users, _load_password_hash, books, SQLiteOfferStorage(books),
        reviews=reviews, wish_lists=wish_lists,
    )


def build_request_handler() -> partial[RequestHandler]:
    return partial(
        RequestHandler,
        factory_builder=scenario_factory_builder(),
        load_user_id=_load_user_id,
        load_user_name=_load_user_name,
        transaction=_transaction,
        load_image=_load_image,
    )
