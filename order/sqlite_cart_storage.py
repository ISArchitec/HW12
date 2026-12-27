from database import carts
from database.cart_item_record import CartItemRecord
from database.cart_record import CartRecord
from order.cart import Cart
from order.i_cart_storage import ICartStorage
from order.i_offer_storage import IOfferStorage
from order.order_item import OrderItem


class SQLiteCartStorage(ICartStorage):
    def __init__(self, offers: IOfferStorage):
        self._offers = offers
        carts.initialize()

    def get_cart(self, user_id: int) -> Cart | None:
        record = carts.get_cart(user_id)
        if record is None:
            return None
        items = (OrderItem(self._offers.get_offer(item.offer_id), item.quantity) for item in record.items)
        return Cart(record.user_id, storage=self, items=items)

    def save(self, cart: Cart) -> None:
        items = tuple(CartItemRecord(item.offer.id, item.quantity) for item in cart.get_items())
        carts.save(CartRecord(cart.user_id, items))
