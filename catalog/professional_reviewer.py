from __future__ import annotations

from typing import TYPE_CHECKING

import book
from book.book_description import BookDescription

if TYPE_CHECKING:
    from catalog.i_professional_review_storage import IProfessionalReviewStorage


class ProfessionalReview:
    def __init__(
        self, id: int, book_description_id: int, reviewer_id: int, text: str,
        status: str = "New", *, storage: "catalog.IProfessionalReviewStorage | None" = None,
    ):
        if not 0 <= id < 2**63:
            raise ValueError("Invalid review ID")
        if not 0 < book_description_id < 2**63:
            raise ValueError("Invalid book ID")
        if not 0 < reviewer_id < 2**63:
            raise ValueError("Invalid reviewer ID")
        if not text.strip():
            raise ValueError("A review requires text")
        self._id = id
        self._book_description_id = book_description_id
        self._reviewer_id = reviewer_id
        self._text = text.strip()
        self._status = status
        self._storage = storage

    @property
    def id(self) -> int:
        return self._id

    @property
    def book_description_id(self) -> int:
        return self._book_description_id

    @property
    def reviewer_id(self) -> int:
        return self._reviewer_id

    @property
    def text(self) -> str:
        return self._text

    @property
    def status(self) -> str:
        return self._status

    def accept(self) -> None:
        if self._status != "New":
            raise ValueError("Only a new review can be accepted")
        self._status = "Accepted"
        if self._storage is not None:
            self._storage.save_review(self)

    def decline(self, reason: str) -> None:
        if self._status != "New":
            raise ValueError("Only a new review can be declined")
        if not reason.strip():
            raise ValueError("A decline requires a reason")
        self._status = "Declined"
        if self._storage is not None:
            self._storage.save_review(self)

    def set_id(self, id: int) -> None:
        self._id = id


class ProfessionalReviewer:
    def __init__(self, id: int, *, storage: "catalog.IProfessionalReviewStorage | None" = None):
        if not 0 < id < 2**63:
            raise ValueError("Invalid reviewer ID")
        self._id = id
        self._storage = storage

    @property
    def id(self) -> int:
        return self._id

    def add_professional_review(self, book_description: BookDescription, text: str) -> ProfessionalReview:
        if self._storage is None:
            raise RuntimeError("Reviewer has no storage")
        review = ProfessionalReview(0, book_description.id, self._id, text, storage=self._storage)
        self._storage.save_review(review)
        return review
