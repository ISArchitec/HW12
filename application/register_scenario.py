import hashlib
import secrets

from account import IUserStorage
from application.i_scenario import IScenario


class RegisterScenario(IScenario):
    def __init__(self, users: IUserStorage, parameters: list[str]):
        if len(parameters) != 2:
            raise ValueError("Expected name and password")
        if not all(value.strip() for value in parameters):
            raise ValueError("Name and password are required")
        name, password = parameters
        self._users = users
        self._name = name.strip()
        self._password = password

    def run(self) -> None:
        salt = secrets.token_bytes(16)
        n, r, p = 2**15, 8, 3
        password = self._password.encode()
        try:
            digest = hashlib.scrypt(
                password, salt=salt, n=n, r=r, p=p, maxmem=64 * 1024**2
            )
        except (ValueError, MemoryError) as error:
            raise RuntimeError("Password hashing unavailable") from error
        password_hash = f"scrypt${n}${r}${p}${salt.hex()}${digest.hex()}"
        if self._users.create_user(self._name, password_hash) is None:
            raise ValueError("Name already taken")
