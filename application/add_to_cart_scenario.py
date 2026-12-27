from account import IUserStorage
from application.i_scenario import IScenario
from book import IBookStorage
from order import Cart, ICartStorage, IOfferStorage


class AddToCartScenario(IScenario):
    def __init__(
        self, users: IUserStorage, books: IBookStorage, offers: IOfferStorage,
        carts: ICartStorage, parameters: list[str],
    ):
        if len(parameters) != 3 or any(len(value) > 19 or not value.isdecimal() for value in parameters):
            raise ValueError("Expected user ID, book ID and quantity")
        user_id, book_id, quantity = map(int, parameters)
        if not all(0 < value < 2**63 for value in (user_id, book_id, quantity)):
            raise ValueError("Invalid user ID, book ID or quantity")
        self._user_id = user_id
        self._book_id = book_id
        self._quantity = quantity
        self._users = users
        self._books = books
        self._offers = offers
        self._carts = carts

    def run(self) -> str:
        user = self._users.get_user_by_id(self._user_id)
        if user is None:
            raise PermissionError("User not found")
        book = self._books.get_book_description(self._book_id)
        if book.actual_offer_id is None:
            raise ValueError("Book has no actual offer")
        try:
            offer = self._offers.get_offer(book.actual_offer_id)
        except KeyError as error:
            raise ValueError("Actual offer is missing") from error
        if offer.is_actual is not True or offer.book_description is None or offer.book_description.id != book.id:
            raise ValueError("Book references an invalid actual offer")
        cart = user.cart
        if cart is None:
            cart = Cart(user.id, storage=self._carts)
        cart.add_offer(offer, self._quantity)
        self._carts.save(cart)
        return "Книга добавлена в корзину."
