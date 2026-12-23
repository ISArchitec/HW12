from account.sqlite_user_storage import SQLiteUserStorage
from application import ScenarioFactory


def build_scenario_factory() -> ScenarioFactory:
    return ScenarioFactory(SQLiteUserStorage())
