from application.i_scenario import IScenario
from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest


class HandleSupportRequestScenario(IScenario):
    def __init__(
        self, requests: ISupportRequestStorage, parameters: list[str],
    ):
        if len(parameters) != 3 or any(
            len(value) > 19 or not value.isdecimal() for value in parameters[:2]
        ):
            raise ValueError("Expected a specialist ID, a request ID and an answer")
        specialist_id, request_id = int(parameters[0]), int(parameters[1])
        if not all(0 < value < 2**63 for value in (specialist_id, request_id)):
            raise ValueError("Invalid specialist ID or request ID")
        answer = parameters[2]
        if not answer.strip():
            raise ValueError("An answer requires text")
        self._specialist_id = specialist_id
        self._request_id = request_id
        self._answer = answer.strip()
        self._requests = requests

    def run(self) -> str:
        request = self._requests.get_support_request(self._request_id)
        if request is None:
            raise KeyError(self._request_id)
        request.set_answer(self._answer)
        self._requests.save(request)
        return "Ответ отправлен покупателю."
