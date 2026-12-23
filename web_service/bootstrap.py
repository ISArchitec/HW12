from functools import partial

from account.sqlite_user_storage import SQLiteUserStorage, _load_password_hash, _load_user_id, _load_user_name, _transaction
from application import ScenarioFactory
from web_service.request_handler import RequestHandler


def build_scenario_factory() -> ScenarioFactory:
    return ScenarioFactory(SQLiteUserStorage(), _load_password_hash)


def build_request_handler() -> partial[RequestHandler]:
    return partial(
        RequestHandler,
        factory=build_scenario_factory(),
        load_user_id=_load_user_id,
        load_user_name=_load_user_name,
        transaction=_transaction,
    )
