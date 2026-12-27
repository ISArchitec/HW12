from account import IUserStorage
from application.i_scenario import IScenario
from book import IBookStorage, IReviewStorage


class AddReviewScenario(IScenario):
    def __init__(
        self, books: IBookStorage, users: IUserStorage, reviews: IReviewStorage, parameters: list[str],
    ):
        if len(parameters) != 4 or not parameters[0].isdecimal() or not parameters[1].isdecimal():
            raise ValueError("Expected user ID, book ID, text and rating")
        user_id, book_id = int(parameters[0]), int(parameters[1])
        if not 0 < user_id < 2**63 or not 0 < book_id < 2**63:
            raise ValueError("Invalid ID")
        if not parameters[2].strip() or parameters[3] not in ("1", "2", "3", "4", "5"):
            raise ValueError("Invalid review")
        self._user_id = user_id
        self._book_id = book_id
        self._text = parameters[2].strip()
        self._rating = int(parameters[3])
        self._books = books
        self._users = users
        self._reviews = reviews

    def run(self) -> str:
        user = self._users.get_user_by_id(self._user_id)
        if user is None:
            raise PermissionError("User not found")
        book = self._books.get_book_description(self._book_id)
        if not user.add_review(self._text, self._rating, book):
            raise ValueError("Invalid review")
        self._reviews.save(user.get_reviews()[-1])
        return "Отзыв отправлен на проверку."
