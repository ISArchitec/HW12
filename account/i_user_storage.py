from typing import Protocol

from account.user import User


class IUserStorage(Protocol):
    def create_user(self, name: str, password_hash: str) -> User | None: ...

    def get_user(self, name: str, password_hash: str) -> User | None: ...

    def save(self, user: User) -> None: ...
