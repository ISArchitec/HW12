from __future__ import annotations

from typing import Protocol

import order


class ICartStorage(Protocol):
    def get_cart(self, user_id: int) -> order.Cart | None: ...

    def save(self, cart: order.Cart) -> None: ...
