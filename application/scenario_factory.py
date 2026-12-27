from collections.abc import Callable

from account import IUserStorage
from application.add_to_cart_scenario import AddToCartScenario
from application.add_review_scenario import AddReviewScenario
from application.delete_review_scenario import DeleteReviewScenario
from application.own_reviews_scenario import OwnReviewsScenario
from application.change_name_scenario import ChangeNameScenario
from application.change_password_scenario import ChangePasswordScenario
from application.i_application_subscriber import IApplicationSubscriber
from application.i_scenario import IScenario
from application.login_scenario import LoginScenario
from application.manage_wish_lists_scenario import ManageWishListsScenario
from application.manage_support_requests_scenario import ManageSupportRequestsScenario
from application.open_book_scenario import OpenBookScenario
from application.register_scenario import RegisterScenario
from application.remove_user_scenario import RemoveUserScenario
from application.search_books_scenario import SearchBooksScenario
from book import IBookStorage, IReviewStorage
from book.i_wish_list_storage import IWishListStorage
from order import ICartStorage, IOfferStorage
from support.i_support_request_storage import ISupportRequestStorage


class ScenarioFactory:
    def __init__(
        self, users: IUserStorage, load_password_hash: Callable[[str], str | None],
        books: IBookStorage, offers: IOfferStorage, subscriber: IApplicationSubscriber,
        reviews: IReviewStorage, wish_lists: IWishListStorage,
        support_requests: ISupportRequestStorage, carts: ICartStorage,
    ):
        self._users = users
        self._books = books
        self._reviews = reviews
        self._wish_lists = wish_lists
        self._support_requests = support_requests
        self._offers = offers
        self._carts = carts
        self._subscriber = subscriber
        self._load_password_hash = load_password_hash

    def create(self, command_name: str, parameters: list[str]) -> IScenario:
        match command_name:
            case "register":
                return RegisterScenario(self._users, parameters)
            case "login":
                return LoginScenario(self._users, parameters, self._load_password_hash)
            case "change_name":
                return ChangeNameScenario(self._users, parameters, self._load_password_hash)
            case "change_password":
                return ChangePasswordScenario(self._users, parameters, self._load_password_hash)
            case "remove_user":
                return RemoveUserScenario(self._users, parameters, self._load_password_hash)
            case "search_books":
                return SearchBooksScenario(self._books, parameters, self._subscriber)
            case "open_book":
                return OpenBookScenario(self._books, self._offers, parameters, self._subscriber)
            case "add_to_cart":
                return AddToCartScenario(self._users, self._books, self._offers, self._carts, parameters)
            case "add_review":
                return AddReviewScenario(self._books, self._users, self._reviews, parameters)
            case "own_reviews":
                return OwnReviewsScenario(self._users, parameters, self._subscriber)
            case "delete_review":
                return DeleteReviewScenario(self._users, self._reviews, parameters)
            case "wish_lists":
                return ManageWishListsScenario(
                    self._users, self._wish_lists, self._books, parameters, self._subscriber,
                )
            case "support_requests":
                return ManageSupportRequestsScenario(
                    self._users, self._support_requests, parameters, self._subscriber,
                )
            case _:
                raise ValueError("Unknown command")
