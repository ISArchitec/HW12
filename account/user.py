from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from account.i_user_storage import IUserStorage


@dataclass(init=False)
class User:
    _name: str
    _id: int
    _password_hash: str | None = field(repr=False, compare=False)
    _storage: "IUserStorage | None" = field(repr=False, compare=False)

    def __init__(
        self, name: str, id: int, password_hash: str | None = None, *, storage: "IUserStorage | None" = None
    ):
        self._storage = storage
        self._id = id
        self._name = name
        self._password_hash = password_hash

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = value

    @property
    def password_hash(self) -> str | None:
        return self._password_hash

    @password_hash.setter
    def password_hash(self, value: str) -> None:
        self._password_hash = value

    def remove(self) -> None:
        if self._storage is None:
            raise RuntimeError("User has no storage")
        self._storage.remove(self)
