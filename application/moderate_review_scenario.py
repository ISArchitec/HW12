from application.i_scenario import IScenario
from book import IReviewStorage, ModerationStatus


class ModerateReviewScenario(IScenario):
    def __init__(
        self, reviews: IReviewStorage, parameters: list[str],
    ):
        if len(parameters) < 3 or len(parameters[0]) > 19 or not parameters[0].isdecimal():
            raise ValueError("Expected a moderator ID, a review ID and an action")
        moderator_id, review_id = int(parameters[0]), int(parameters[1])
        if not all(0 < value < 2**63 for value in (moderator_id, review_id)):
            raise ValueError("Invalid moderator ID or review ID")
        action = parameters[2]
        if action not in ("accept", "decline"):
            raise ValueError("Unknown moderation action")
        reason = parameters[3] if len(parameters) > 3 else ""
        if action == "decline" and not reason.strip():
            raise ValueError("A decline requires a reason")
        self._moderator_id = moderator_id
        self._review_id = review_id
        self._action = action
        self._reason = reason.strip()
        self._reviews = reviews

    def run(self) -> str:
        reviews = list(self._reviews.get_reviews_for(self._moderator_id))
        review = next((item for item in reviews if item.id == self._review_id), None)
        if review is None:
            raise KeyError(self._review_id)
        if self._action == "accept":
            review.accept()
            return "Отзыв одобрен."
        review.decline(self._reason)
        return "Отзыв отклонён."
