from collections.abc import Callable

from account import IUserStorage
from application._credentials import parse_change, verify_credentials
from application.i_scenario import IScenario


class ChangeNameScenario(IScenario):
    def __init__(
        self, users: IUserStorage, parameters: list[str],
        load_password_hash: Callable[[str], str | None],
    ):
        self._name, self._password, new_name = parse_change(parameters)
        self._new_name = new_name.strip()
        if self._new_name == self._name:
            raise ValueError("Name unchanged")
        self._users = users
        self._load_password_hash = load_password_hash

    def run(self) -> None:
        user = verify_credentials(
            self._users, self._load_password_hash, self._name, self._password
        )
        user.name = self._new_name
        self._users.save(user)
