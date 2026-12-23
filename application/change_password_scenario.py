import secrets
from collections.abc import Callable

from account import IUserStorage
from application._credentials import hash_password, parse_change, verify_credentials
from application.i_scenario import IScenario


class ChangePasswordScenario(IScenario):
    def __init__(
        self, users: IUserStorage, parameters: list[str],
        load_password_hash: Callable[[str], str | None],
    ):
        self._name, self._password, self._new_password = parse_change(parameters)
        if self._new_password == self._password:
            raise ValueError("Password unchanged")
        self._users = users
        self._load_password_hash = load_password_hash

    def run(self) -> None:
        user = verify_credentials(
            self._users, self._load_password_hash, self._name, self._password
        )
        user.password_hash = hash_password(self._new_password, secrets.token_bytes(16))
        self._users.save(user)
