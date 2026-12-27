from typing import Protocol

from book.review import Review


class IReviewStorage(Protocol):
    def get_review(self, id: int) -> Review: ...

    def save(self, review: Review) -> None: ...

    def delete(self, review: Review) -> None: ...
