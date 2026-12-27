from book.i_review_storage import IReviewStorage
from book.moderation_status import ModerationStatus
from book.review import Review
from database import reviews
from database.review_record import ReviewRecord


class SQLiteReviewStorage(IReviewStorage):
    def __init__(self):
        reviews.initialize()

    def _review(self, record: ReviewRecord) -> Review:
        return Review(
            record.id, record.text, record.rating, record.user_id, ModerationStatus.ACCEPTED,
            storage=self if record.text is None else None,
        )

    def get_review(self, id: int) -> Review:
        return self._review(reviews.get_review(id))

    def _for_books(self, ids: list[int], *, include_text: bool) -> dict[int, list[Review]]:
        grouped = {}
        for record in reviews.for_books(ids, include_text=include_text):
            grouped.setdefault(record.book_description_id, []).append(self._review(record))
        return grouped
