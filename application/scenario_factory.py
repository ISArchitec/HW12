from collections.abc import Callable

from account import IUserStorage
from application.i_scenario import IScenario
from application.login_scenario import LoginScenario
from application.register_scenario import RegisterScenario


class ScenarioFactory:
    def __init__(self, users: IUserStorage, load_password_hash: Callable[[str], str | None]):
        self._users = users
        self._load_password_hash = load_password_hash

    def create(self, command_name: str, parameters: list[str]) -> IScenario:
        match command_name:
            case "register":
                return RegisterScenario(self._users, parameters)
            case "login":
                return LoginScenario(self._users, parameters, self._load_password_hash)
            case _:
                raise ValueError("Unknown command")
