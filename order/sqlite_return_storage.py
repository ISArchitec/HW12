from order.i_return_storage import IReturnStorage
from order.return_ import Return
from database import deliveries


class SQLiteReturnStorage(IReturnStorage):
    def __init__(self):
        deliveries.initialize()

    def save(self, return_: Return) -> None:
        if return_.id != 0:
            raise ValueError("Expected a new return")
        record_id = deliveries.save_return(0, return_.order_id, return_.total_amount, ())
        return_.set_id(record_id)
