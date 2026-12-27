from account import IUserStorage
from application.i_application_subscriber import IApplicationSubscriber
from application.i_scenario import IScenario


class OwnReviewsScenario(IScenario):
    def __init__(self, users: IUserStorage, parameters: list[str], subscriber: IApplicationSubscriber):
        if not 1 <= len(parameters) <= 2 or any(
            len(parameter) > 19 or not parameter.isdecimal() for parameter in parameters
        ):
            raise ValueError("Expected a user ID and optional book ID")
        self._user_id = int(parameters[0])
        self._book_id = int(parameters[1]) if len(parameters) == 2 else None
        if not 0 < self._user_id < 2**63 or self._book_id is not None and not 0 < self._book_id < 2**63:
            raise ValueError("Invalid ID")
        self._users = users
        self._subscriber = subscriber

    def run(self) -> None:
        user = self._users.get_user_by_id(self._user_id)
        if user is None:
            raise PermissionError("User not found")
        reviews = user.get_reviews()
        if self._book_id is not None:
            reviews = tuple(review for review in reviews if review.book_description_id == self._book_id)
        self._subscriber.on_own_reviews_found(reviews)
