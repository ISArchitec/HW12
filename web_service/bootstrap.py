from account.sqlite_user_storage import SQLiteUserStorage, _load_password_hash
from application import ScenarioFactory


def build_scenario_factory() -> ScenarioFactory:
    return ScenarioFactory(SQLiteUserStorage(), _load_password_hash)
