import database
from account.i_user_storage import IUserStorage
from account.user import User


class SQLiteUserStorage(IUserStorage):
    def __init__(self):
        database.initialize()

    def create_user(self, name: str, password_hash: str) -> User | None:
        record = database.insert_user(database.UserCredentials(name, password_hash))
        return User(name=record.name, id=record.id) if record else None

    def get_user(self, name: str, password_hash: str) -> User | None:
        record = database.find_user(database.UserCredentials(name, password_hash))
        return User(name=record.name, id=record.id) if record else None


def _load_password_hash(name: str) -> str | None:
    return database.read_password_hash(name)
