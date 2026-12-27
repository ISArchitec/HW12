from account import IUserStorage
from application.i_application_subscriber import IApplicationSubscriber
from application.i_scenario import IScenario
from support.i_support_request_storage import ISupportRequestStorage


class ManageSupportRequestsScenario(IScenario):
    def __init__(
        self, users: IUserStorage, requests: ISupportRequestStorage,
        parameters: list[str], subscriber: IApplicationSubscriber,
    ):
        if len(parameters) < 2:
            raise ValueError("Expected a user ID and support request action")
        user_id_text = parameters[0]
        if len(user_id_text) > 19 or not user_id_text.isascii() or not user_id_text.isdecimal():
            raise ValueError("Invalid user ID")
        user_id = int(user_id_text)
        if not 0 < user_id < 2**63:
            raise ValueError("Invalid user ID")

        action = parameters[1]
        if action == "list":
            if len(parameters) != 2:
                raise ValueError("Invalid list parameters")
            text = ""
        elif action == "create":
            if len(parameters) != 3:
                raise ValueError("Invalid create parameters")
            text = parameters[2]
            if not text.strip():
                raise ValueError("A support request requires text")
        else:
            raise ValueError("Unknown support request action")

        self._user_id = user_id
        self._action = action
        self._text = text
        self._users = users
        self._requests = requests
        self._subscriber = subscriber

    def run(self) -> str | None:
        user = self._users.get_user_by_id(self._user_id)
        if user is None:
            raise PermissionError("User not found")
        if self._action == "list":
            self._subscriber.on_support_requests_found(user.get_support_requests())
            return
        if not user.add_support_request(self._text):
            raise ValueError("Invalid support request")
        self._requests.save(user.get_support_requests()[-1])
        return "Обращение отправлено."
