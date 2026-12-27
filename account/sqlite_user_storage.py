import database
from account.i_user_storage import IUserStorage
from account.user import User
from book import IReviewStorage, Review
from book.i_wish_list_storage import IWishListStorage
from database import carts, reviews, support_requests
from order import Cart, ICartStorage
from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest


class SQLiteUserStorage(IUserStorage):
    def __init__(
        self, review_storage: IReviewStorage, wish_list_storage: IWishListStorage,
        support_request_storage: ISupportRequestStorage, cart_storage: ICartStorage,
    ):
        self._review_storage = review_storage
        self._wish_list_storage = wish_list_storage
        self._support_request_storage = support_request_storage
        self._cart_storage = cart_storage
        database.initialize()
        reviews.initialize()

    def _make_user(self, id: int, name: str, password_hash: str) -> User:
        review_ids = reviews.for_user(id)
        history = (Review(review_id, storage=self._review_storage) for review_id in review_ids)
        request_ids = support_requests.for_user(id)
        support_history = (
            SupportRequest(request_id, storage=self._support_request_storage) for request_id in request_ids
        )
        wish_lists = self._wish_list_storage.find(id, "")
        cart = Cart(id, storage=self._cart_storage, items=None) if carts.exists(id) else None
        return User(
            name, id, password_hash, storage=self, reviews=history,
            support_requests=support_history, wish_lists=wish_lists, cart=cart,
        )

    def get_user_by_id(self, id: int) -> User | None:
        account = database.read_account_by_id(id)
        return self._make_user(id, *account) if account is not None else None

    def create_user(self, name: str, password_hash: str) -> User | None:
        record = database.insert_user(database.UserCredentials(name, password_hash))
        return self._make_user(record.id, record.name, password_hash) if record else None

    def get_user(self, name: str, password_hash: str) -> User | None:
        record = database.find_user(database.UserCredentials(name, password_hash))
        return self._make_user(record.id, record.name, password_hash) if record else None

    def save(self, user: User) -> None:
        if user.password_hash is None:
            raise PermissionError("Missing credentials")
        with database.atomic(write=True):
            database.save_user(user.id, database.UserCredentials(user.name, user.password_hash))
            for wish_list in user.get_wish_lists():
                self._wish_list_storage.save(wish_list)

    def remove(self, user: User) -> None:
        database.remove_user(user.id, user.password_hash)


_transaction = database.transaction


def _load_password_hash(name: str) -> str | None:
    return database.read_password_hash(name)


def _load_user_id(name: str) -> int | None:
    return database.read_user_id(name)


def _load_user_name(user_id: int) -> str | None:
    return database.read_user_name(user_id)
