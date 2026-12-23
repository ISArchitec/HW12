import hmac
from collections.abc import Callable

from account import IUserStorage
from application._credentials import hash_format, hash_password, parse_credentials
from application.i_scenario import IScenario


class LoginScenario(IScenario):
    def __init__(
        self, users: IUserStorage, parameters: list[str], load_password_hash: Callable[[str], str | None]
    ):
        self._name, self._password = parse_credentials(parameters)
        self._users = users
        self._load_password_hash = load_password_hash

    def run(self) -> None:
        stored = self._load_password_hash(self._name)
        match = hash_format.fullmatch(stored or "")
        # Run scrypt even when there is no matching account.
        salt = bytes.fromhex(match[1]) if match else bytes(16)
        candidate = hash_password(self._password, salt)
        if not match or not hmac.compare_digest(candidate, stored):
            raise PermissionError("Invalid credentials")
        if self._users.get_user(self._name, candidate) is None:
            raise PermissionError("Invalid credentials")
