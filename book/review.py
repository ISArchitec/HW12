import book
from book.moderation_status import ModerationStatus


class Review:
    def __init__(
        self, id: int, text: str | None = None, rating: int | None = None,
        user_id: int | None = None, moderation_status: ModerationStatus | None = None,
        *, book_description_id: int | None = None, storage: "book.IReviewStorage | None" = None,
    ):
        if rating is not None and not 1 <= rating <= 5:
            raise ValueError("Rating must be from 1 to 5")
        if moderation_status is ModerationStatus.ACCEPTED:
            if text is None or not text.strip() or rating is None:
                raise ValueError("An accepted review requires text and a rating")
        self._book_description_id = book_description_id
        self._id = id
        self._text = text
        self._rating = rating
        self._user_id = user_id
        self._moderation_status = moderation_status
        self._storage = storage

    def _load(self) -> None:
        if self._storage is None:
            return
        loaded = self._storage.get_review(self.id)
        self._book_description_id = loaded._book_description_id
        self._text = loaded.text
        self._rating = loaded.rating
        self._user_id = loaded.user_id
        self._moderation_status = loaded.get_moderation_status()
        self._storage = None

    @property
    def id(self) -> int:
        return self._id

    @property
    def book_description_id(self) -> int | None:
        if self._book_description_id is None:
            self._load()
        return self._book_description_id

    @property
    def text(self) -> str | None:
        if self._text is None:
            self._load()
        return self._text

    @property
    def rating(self) -> int | None:
        if self._rating is None:
            self._load()
        return self._rating

    @property
    def user_id(self) -> int | None:
        if self._user_id is None:
            self._load()
        return self._user_id

    def get_moderation_status(self) -> ModerationStatus | None:
        if self._moderation_status is None:
            self._load()
        return self._moderation_status

    def accept(self) -> None:
        if self.get_moderation_status() is not ModerationStatus.NEW:
            raise ValueError("Only a new review can be accepted")
        self._moderation_status = ModerationStatus.ACCEPTED
        if self._storage is not None:
            self._storage.set_moderation_status(self, ModerationStatus.ACCEPTED)

    def decline(self, reason: str) -> None:
        if self.get_moderation_status() is not ModerationStatus.NEW:
            raise ValueError("Only a new review can be declined")
        if not reason or not reason.strip():
            raise ValueError("A decline requires a reason")
        self._moderation_status = ModerationStatus.DECLINED
        if self._storage is not None:
            self._storage.set_moderation_status(self, ModerationStatus.DECLINED)
