import database
from account.i_user_storage import IUserStorage
from account.user import User


class SQLiteUserStorage(IUserStorage):
    def __init__(self):
        database.initialize()

    def create_user(self, name: str, password_hash: str) -> User | None:
        record = database.insert_user(database.UserCredentials(name, password_hash))
        return User(name=record.name, id=record.id, password_hash=password_hash, storage=self) if record else None

    def get_user(self, name: str, password_hash: str) -> User | None:
        record = database.find_user(database.UserCredentials(name, password_hash))
        return User(name=record.name, id=record.id, password_hash=password_hash, storage=self) if record else None

    def save(self, user: User) -> None:
        if user.password_hash is None:
            raise PermissionError("Missing credentials")
        database.save_user(user.id, database.UserCredentials(user.name, user.password_hash))

    def remove(self, user: User) -> None:
        database.remove_user(user.id, user.password_hash)


_transaction = database.transaction


def _load_password_hash(name: str) -> str | None:
    return database.read_password_hash(name)


def _load_user_id(name: str) -> int | None:
    return database.read_user_id(name)


def _load_user_name(user_id: int) -> str | None:
    return database.read_user_name(user_id)
