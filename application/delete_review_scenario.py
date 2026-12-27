from account import IUserStorage
from application.i_scenario import IScenario
from book import IReviewStorage, ModerationStatus


class DeleteReviewScenario(IScenario):
    def __init__(self, users: IUserStorage, reviews: IReviewStorage, parameters: list[str]):
        if len(parameters) != 2 or not all(parameter.isdecimal() for parameter in parameters):
            raise ValueError("Expected user ID and review ID")
        self._user_id, self._review_id = map(int, parameters)
        if not 0 < self._user_id < 2**63 or not 0 < self._review_id < 2**63:
            raise ValueError("Invalid ID")
        self._users = users
        self._reviews = reviews

    def run(self) -> str:
        if self._users.get_user_by_id(self._user_id) is None:
            raise PermissionError("User not found")
        review = self._reviews.get_review(self._review_id)
        if review.user_id != self._user_id or review.get_moderation_status() not in (
            ModerationStatus.NEW, ModerationStatus.DECLINED,
        ):
            raise PermissionError("Review cannot be deleted")
        self._reviews.delete(review)
        return "Отзыв удалён."
