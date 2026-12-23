import hashlib
import re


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


def hash_password(password: str, salt: bytes) -> str:
    encoded = password.encode()
    try:
        digest = hashlib.scrypt(
            encoded, salt=salt, n=n, r=r, p=p, maxmem=64 * 1024**2
        )
    except (ValueError, MemoryError) as error:
        raise RuntimeError("Password hashing unavailable") from error
    return f"{hash_prefix}{salt.hex()}${digest.hex()}"
