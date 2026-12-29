from application.i_scenario import IScenario
from book import BookDescription, IBookStorage
from catalog import IProfessionalReviewStorage, ProfessionalReviewer


class PublishProfessionalReviewScenario(IScenario):
    def __init__(
        self, reviews: IProfessionalReviewStorage, books: IBookStorage, parameters: list[str],
    ):
        if len(parameters) != 3 or any(
            len(value) > 19 or not value.isdecimal() for value in parameters[:2]
        ):
            raise ValueError("Expected a reviewer ID, a book ID and a review text")
        reviewer_id, book_id = int(parameters[0]), int(parameters[1])
        if not all(0 < value < 2**63 for value in (reviewer_id, book_id)):
            raise ValueError("Invalid reviewer ID or book ID")
        text = parameters[2]
        if not text.strip():
            raise ValueError("A review requires text")
        self._reviewer_id = reviewer_id
        self._book_id = book_id
        self._text = text.strip()
        self._reviews = reviews
        self._books = books

    def run(self) -> str:
        reviewer = ProfessionalReviewer(self._reviewer_id, storage=self._reviews)
        book = BookDescription(self._book_id, storage=self._books)
        review = reviewer.add_professional_review(book, self._text)
        return f"Рецензия опубликована с идентификатором {review.id}."
