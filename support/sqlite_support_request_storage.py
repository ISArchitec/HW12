from database import support_requests
from database.support_request_record import SupportRequestRecord
from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest


class SQLiteSupportRequestStorage(ISupportRequestStorage):
    def __init__(self):
        support_requests.initialize()

    @staticmethod
    def _request(record: SupportRequestRecord) -> SupportRequest:
        return SupportRequest(record.id, record.text, record.user_id, record.answer)

    def get_support_request(self, id: int) -> SupportRequest:
        return self._request(support_requests.get_support_request(id))

    def get_support_requests(self) -> list[SupportRequest]:
        return [self._request(record) for record in support_requests.get_support_requests()]

    def save(self, request: SupportRequest) -> None:
        text = request.text
        if text is None:
            raise ValueError("A saved support request requires text")
        user_id = request.user_id
        record = SupportRequestRecord(request.id, text, user_id, request.get_answer())
        saved_id = support_requests.save(record)
        if request.id == 0:
            request._id = saved_id
