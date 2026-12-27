from account import IUserStorage
from application.i_application_subscriber import IApplicationSubscriber
from application.i_scenario import IScenario


class OwnReviewsScenario(IScenario):
    def __init__(self, users: IUserStorage, parameters: list[str], subscriber: IApplicationSubscriber):
        if len(parameters) != 1 or not parameters[0].isdecimal():
            raise ValueError("Expected one user ID")
        self._user_id = int(parameters[0])
        if not 0 < self._user_id < 2**63:
            raise ValueError("Invalid user ID")
        self._users = users
        self._subscriber = subscriber

    def run(self) -> None:
        user = self._users.get_user_by_id(self._user_id)
        if user is None:
            raise PermissionError("User not found")
        self._subscriber.on_own_reviews_found(user.get_reviews())
