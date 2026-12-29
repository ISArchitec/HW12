from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from book.moderation_status import ModerationStatus
from book.review import Review


class IReviewStorage(Protocol):
    def get_review(self, id: int) -> Review: ...

    def save(self, review: Review) -> None: ...

    def delete(self, review: Review) -> None: ...

    def set_moderation_status(self, review: Review, status: ModerationStatus) -> None: ...

    def get_reviews_for(self, moderator_id: int) -> Iterable[Review]: ...
