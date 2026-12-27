from collections.abc import Callable

from account import IUserStorage
from application._credentials import parse_credentials, verify_credentials
from application.i_scenario import IScenario


class RemoveUserScenario(IScenario):
    def __init__(
        self, users: IUserStorage, parameters: list[str], load_password_hash: Callable[[str], str | None]
    ):
        self._name, self._password = parse_credentials(parameters)
        self._users = users
        self._load_password_hash = load_password_hash

    def run(self) -> str:
        user = verify_credentials(self._users, self._load_password_hash, self._name, self._password)
        user.remove()
        return "Учётная запись удалена."
