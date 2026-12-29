from collections.abc import Iterable
from decimal import Decimal

import order.i_cart_storage
import order.i_order_storage
from order.offer import Offer
from order.order import Order
from order.order_item import OrderItem


class Cart:
    def __init__(
        self, user_id: int, *, storage: "order.i_cart_storage.ICartStorage",
        items: Iterable[OrderItem] | None = (),
    ):
        if user_id <= 0:
            raise ValueError("A cart requires a positive user ID")
        if storage is None:
            raise ValueError("A cart requires storage")
        self._user_id = user_id
        self._storage = storage
        self._items: list[OrderItem] | None = None if items is None else []
        if items is not None:
            offer_ids = set()
            for item in items:
                if item.offer.id in offer_ids:
                    raise ValueError("A cart cannot contain duplicate offers")
                offer_ids.add(item.offer.id)
                self._items.append(item)

    def _load(self) -> None:
        if self._items is not None:
            return
        loaded = self._storage.get_cart(self._user_id)
        if loaded is None:
            raise KeyError(self._user_id)
        if loaded.user_id != self._user_id or loaded._items is None:
            raise ValueError("Storage returned an invalid cart")
        self._items = list(loaded.get_items())

    @property
    def user_id(self) -> int:
        return self._user_id

    def get_items(self) -> Iterable[OrderItem]:
        self._load()
        return tuple(self._items)

    def get_price(self) -> Decimal:
        self._load()
        return sum((item.get_price() for item in self._items), Decimal("0"))

    def add_offer(self, offer: Offer, quantity: int) -> None:
        if quantity < 1:
            raise ValueError("A cart requires a positive quantity")
        if offer.is_actual is not True or offer.book_description is None:
            raise ValueError("A cart requires an actual offer with a book")
        price = offer.price
        if price is None or not price.is_finite() or price < 0:
            raise ValueError("A cart requires a finite non-negative price")
        self._load()
        for index, item in enumerate(self._items):
            if item.offer.id == offer.id:
                total_quantity = item.quantity + quantity
                if total_quantity > offer.get_amount():
                    raise ValueError("Not enough books available")
                self._items[index] = OrderItem(offer, total_quantity)
                return
        if quantity > offer.get_amount():
            raise ValueError("Not enough books available")
        self._items.append(OrderItem(offer, quantity))

    def remove_offer(self, offer_id: int) -> None:
        self._load()
        for index, item in enumerate(self._items):
            if item.offer.id == offer_id:
                del self._items[index]
                self._storage.save(self)
                return
        raise KeyError(offer_id)

    def create_order(self, orders: "order.i_order_storage.IOrderStorage") -> Order:
        self._load()
        if not self._items:
            raise ValueError("Cart is empty")
        order = Order(0, self._user_id, self._items, storage=orders)
        orders.save(order)
        return order
