import support.i_support_request_storage


class SupportRequest:
    def __init__(
        self, id: int, text: str | None = None, user_id: int | None = None,
        answer: str | None = None, *,
        storage: "support.i_support_request_storage.ISupportRequestStorage | None" = None,
    ):
        if id < 0 or user_id is not None and user_id <= 0:
            raise ValueError("Invalid support request identity")
        if text is not None and not text.strip():
            raise ValueError("A support request requires nonblank text")
        if id == 0 and (text is None or user_id is None):
            raise ValueError("A new support request requires text and an author")
        self._id = id
        self._text = text
        self._user_id = user_id
        self._answer = answer
        self._storage = storage
        self._loaded = id == 0 or storage is None

    def _load(self) -> None:
        if self._loaded:
            return
        loaded = self._storage.get_support_request(self._id)
        if loaded.id != self._id or not loaded._loaded:
            raise ValueError("Storage returned an invalid support request")
        self._text = loaded.text
        self._user_id = loaded.user_id
        self._answer = loaded.get_answer()
        self._storage = None
        self._loaded = True

    @property
    def id(self) -> int:
        return self._id

    @property
    def text(self) -> str | None:
        self._load()
        return self._text

    @property
    def user_id(self) -> int | None:
        self._load()
        return self._user_id

    def get_answer(self) -> str | None:
        self._load()
        return self._answer

    def set_answer(self, answer: str) -> None:
        self._load()
        self._answer = answer
