from order.i_order_storage import IOrderStorage
from order.i_offer_storage import IOfferStorage
from order.order import Order
from order.order_item import OrderItem
from database import orders


class SQLiteOrderStorage(IOrderStorage):
    def __init__(self, offers: IOfferStorage):
        self._offers = offers
        orders.initialize()

    def get_order(self, id: int) -> Order | None:
        loaded = orders.get_order(id)
        if loaded is None:
            return None
        record, items = loaded
        order_items = [
            OrderItem(self._offers.get_offer(item.offer_id), item.quantity) for item in items
        ]
        return Order(record.id, record.user_id, order_items, record.status, storage=self)

    def save(self, order: Order) -> None:
        if order.id != 0:
            raise ValueError("Expected a new order")
        items = tuple(OrderItemRecord(item.offer.id, item.quantity) for item in order.get_items())
        record_id = orders.save_order(0, order.user_id, order.status, items)
        order.set_id(record_id)

    def get_new_orders(self) -> tuple[Order, ...]:
        result = []
        for record in orders.new_orders():
            result.append(Order(record.id, record.user_id, [], record.status, storage=self))
        return tuple(result)
