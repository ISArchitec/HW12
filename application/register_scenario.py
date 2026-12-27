import secrets

from account import IUserStorage
from application._credentials import hash_password, parse_credentials
from application.i_scenario import IScenario


class RegisterScenario(IScenario):
    def __init__(self, users: IUserStorage, parameters: list[str]):
        self._name, self._password = parse_credentials(parameters)
        self._users = users

    def run(self) -> str:
        password_hash = hash_password(self._password, secrets.token_bytes(16))
        if self._users.create_user(self._name, password_hash) is None:
            raise ValueError("Name already taken")
        return "Учётная запись создана."
