from dataclasses import dataclass, field


@dataclass(frozen=True)
class UserCredentials:
    name: str
    password_hash: str = field(repr=False)
