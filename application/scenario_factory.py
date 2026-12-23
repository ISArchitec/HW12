from account import IUserStorage
from application.i_scenario import IScenario
from application.register_scenario import RegisterScenario


class ScenarioFactory:
    def __init__(self, users: IUserStorage):
        self._users = users

    def create(self, command_name: str, parameters: list[str]) -> IScenario:
        match command_name:
            case "register":
                return RegisterScenario(self._users, parameters)
            case _:
                raise ValueError("Unknown command")
