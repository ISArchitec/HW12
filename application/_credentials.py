import hashlib
import hmac
import re
from collections.abc import Callable

from account import IUserStorage, User


n, r, p = 2**15, 8, 3
hash_prefix = f"scrypt${n}${r}${p}$"
hash_format = re.compile(re.escape(hash_prefix) + r"([0-9a-f]{32})\$[0-9a-f]{128}")


def parse_credentials(parameters: list[str]) -> tuple[str, str]:
    if len(parameters) != 2:
        raise ValueError("Expected name and password")
    if not all(value.strip() for value in parameters):
        raise ValueError("Name and password are required")
    name, password = parameters
    return name.strip(), password


def parse_change(parameters: list[str]) -> tuple[str, str, str]:
    if len(parameters) != 3:
        raise ValueError("Expected name, current password and new value")
    name, password = parse_credentials(parameters[:2])
    value = parameters[2]
    if not value.strip():
        raise ValueError("New value is required")
    return name, password, value


def hash_password(password: str, salt: bytes) -> str:
    encoded = password.encode()
    try:
        digest = hashlib.scrypt(
            encoded, salt=salt, n=n, r=r, p=p, maxmem=64 * 1024**2
        )
    except (ValueError, MemoryError) as error:
        raise RuntimeError("Password hashing unavailable") from error
    return f"{hash_prefix}{salt.hex()}${digest.hex()}"


def verify_credentials(
    users: IUserStorage, load_password_hash: Callable[[str], str | None], name: str, password: str
) -> User:
    stored = load_password_hash(name)
    match = hash_format.fullmatch(stored or "")
    salt = bytes.fromhex(match[1]) if match else bytes(16)
    candidate = hash_password(password, salt)
    if not match or not hmac.compare_digest(candidate, stored):
        raise PermissionError("Invalid credentials")
    user = users.get_user(name, candidate)
    if user is None:
        raise PermissionError("Invalid credentials")
    return user
