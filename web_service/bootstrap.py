import os
from functools import partial
from pathlib import Path

from account.sqlite_user_storage import SQLiteUserStorage, _load_password_hash, _load_user_id, _load_user_name, _transaction
from application import ScenarioFactory
from book.sqlite_book_storage import SQLiteBookStorage, _initialize_images, _load_image
from book.sqlite_review_storage import SQLiteReviewStorage
from book.sqlite_wish_list_storage import SQLiteWishListStorage
from catalog.sqlite_catalog_storage import SQLiteCatalogStorage
from order.sqlite_cart_storage import SQLiteCartStorage
from order.sqlite_delivery_storage import SQLiteDeliveryStorage
from order.sqlite_offer_storage import SQLiteOfferStorage
from order.sqlite_order_storage import SQLiteOrderStorage
from order.sqlite_return_storage import SQLiteReturnStorage
from payment.sqlite_payment_storage import SQLitePaymentStorage
from support.sqlite_support_request_storage import SQLiteSupportRequestStorage
from web_service.request_handler import RequestHandler


def scenario_factory_builder() -> partial[ScenarioFactory]:
    reviews = SQLiteReviewStorage()
    books = SQLiteBookStorage(reviews)
    wish_lists = SQLiteWishListStorage(books)
    support_requests = SQLiteSupportRequestStorage()
    offers = SQLiteOfferStorage(books)
    carts = SQLiteCartStorage(offers)
    orders = SQLiteOrderStorage(offers)
    deliveries = SQLiteDeliveryStorage()
    returns = SQLiteReturnStorage()
    payments = SQLitePaymentStorage()
    catalogs = SQLiteCatalogStorage(books)
    users = SQLiteUserStorage(reviews, wish_lists, support_requests, carts)
    covers = Path(__file__).parent.parent / "database" / "covers" if "HW12_SEED_DEMO_DATA" in os.environ else None
    _initialize_images(covers)
    return partial(
        ScenarioFactory, users, _load_password_hash, books, offers,
        reviews=reviews, wish_lists=wish_lists, support_requests=support_requests, carts=carts,
        orders=orders, deliveries=deliveries, returns=returns, payments=payments, catalogs=catalogs,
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
