from book.i_review_storage import IReviewStorage
from book.moderation_status import ModerationStatus
from book.review import Review
from database import reviews
from database.review_record import ReviewRecord


class SQLiteReviewStorage(IReviewStorage):
    def __init__(self):
        reviews.initialize()

    @staticmethod
    def _review(record: ReviewRecord, storage: "SQLiteReviewStorage | None" = None) -> Review:
        return Review(
            record.id, record.text, record.rating, record.user_id, ModerationStatus(record.moderation_status),
            book_description_id=record.book_description_id, storage=storage,
        )

    def get_review(self, id: int) -> Review:
        return self._review(reviews.get_review(id))

    def save(self, review: Review) -> None:
        if review.id != 0 or review.get_moderation_status() is not ModerationStatus.NEW:
            raise ValueError("Expected a new review")
        if review._book_description_id is None or review.user_id is None:
            raise ValueError("A review requires a book and an author")
        if review.text is None or not review.text.strip() or review.rating is None:
            raise ValueError("A review requires text and a rating")
        record = ReviewRecord(
            review.id, review._book_description_id, review.text, review.rating, review.user_id, ModerationStatus.NEW.value
        )
        review._id = reviews.save(record)

    def set_moderation_status(self, review: Review, status: ModerationStatus) -> None:
        if review.id == 0:
            raise ValueError("Cannot moderate an unsaved review")
        reviews.set_moderation_status(review.id, status.value)
        review._moderation_status = status

    def delete(self, review: Review) -> None:
        if review.user_id is None:
            raise PermissionError("The review has no author")
        if review.get_moderation_status() not in (ModerationStatus.NEW, ModerationStatus.DECLINED):
            raise PermissionError("Only unpublished reviews can be deleted")
        reviews.delete(review.id, review.user_id)

    def get_reviews_for(self, moderator_id: int) -> list[Review]:
        if not 0 < moderator_id < 2**63:
            raise ValueError("Invalid moderator ID")
        return [self._review(record, storage=self) for record in reviews.pending_reviews()]

    def _for_books(self, ids: list[int]) -> dict[int, list[Review]]:
        grouped = {}
        for record in reviews.for_books(ids):
            grouped.setdefault(record.book_description_id, []).append(self._review(record))
        return grouped
