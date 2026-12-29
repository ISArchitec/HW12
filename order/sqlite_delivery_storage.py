from order.delivery import Delivery
from order.i_delivery_storage import IDeliveryStorage
from database import deliveries


class SQLiteDeliveryStorage(IDeliveryStorage):
    def __init__(self):
        deliveries.initialize()

    def get_delivery(self, id: int) -> Delivery | None:
        record = deliveries.get_delivery(id)
        if record is None:
            return None
        return Delivery(record.id, record.order_id, record.status, storage=self)

    def save(self, delivery: Delivery) -> None:
        if delivery.id != 0:
            raise ValueError("Expected a new delivery")
        record_id = deliveries.save_delivery(0, delivery.order_id, delivery.status)
        delivery.set_id(record_id)

    def get_new_deliveries_for_order(self, order_id: int) -> tuple[Delivery, ...]:
        result = []
        for record in deliveries.deliveries_for_order(order_id):
            if record.status == "new":
                result.append(Delivery(record.id, record.order_id, record.status, storage=self))
        return tuple(result)
