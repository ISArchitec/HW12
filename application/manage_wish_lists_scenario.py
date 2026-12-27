from account import IUserStorage
from application.i_application_subscriber import IApplicationSubscriber
from application.i_scenario import IScenario
from book import BookDescription, IBookStorage
from book.i_wish_list_storage import IWishListStorage
from book.wish_list import WishList


class ManageWishListsScenario(IScenario):
    def __init__(
        self, users: IUserStorage, wish_lists: IWishListStorage, books: IBookStorage,
        parameters: list[str], subscriber: IApplicationSubscriber,
    ):
        if len(parameters) < 2 or len(parameters[0]) > 19 or not parameters[0].isdecimal():
            raise ValueError("Expected a user ID and wish list action")
        self._user_id = int(parameters[0])
        if not 0 < self._user_id < 2**63:
            raise ValueError("Invalid user ID")

        self._action = parameters[1]
        if self._action == "list":
            expected = 2
        elif self._action in ("create", "delete"):
            expected = 3
        elif self._action in ("add", "remove_book"):
            expected = 4
        else:
            raise ValueError("Unknown wish list action")
        if len(parameters) != expected:
            raise ValueError("Invalid wish list parameters")

        name = parameters[2] if expected >= 3 else ""
        if expected >= 3 and not name.strip():
            raise ValueError("A wish list requires a name")
        self._name = name
        self._book_id = 0
        if expected == 4:
            book_id = parameters[3]
            if len(book_id) > 19 or not book_id.isdecimal():
                raise ValueError("Invalid book ID")
            self._book_id = int(book_id)
            if not 0 < self._book_id < 2**63:
                raise ValueError("Invalid book ID")
        self._users = users
        self._wish_lists = wish_lists
        self._books = books
        self._subscriber = subscriber

    def run(self) -> str | None:
        user = self._users.get_user_by_id(self._user_id)
        if user is None:
            raise PermissionError("User not found")
        if self._action == "list":
            self._subscriber.on_wish_lists_found(user.get_wish_lists())
            return
        if self._action == "create":
            wish_list = WishList(self._name, user.id, storage=self._wish_lists)
            if not user.create_wish_list(wish_list):
                raise FileExistsError("Wish list already exists")
            self._users.save(user)
            return "Список создан."
        wish_list = next((item for item in user.get_wish_lists() if item.name == self._name), None)
        if wish_list is None:
            raise KeyError(self._name)
        if self._action == "delete":
            wish_list.remove()
            return "Список удалён."
        book = BookDescription(self._book_id, storage=self._books)
        if self._action == "add":
            wish_list.add_book_description(book)
        else:
            wish_list.remove_book_description(book)
        self._wish_lists.save(wish_list)
        return "Книга добавлена в список." if self._action == "add" else "Книга удалена из списка."
