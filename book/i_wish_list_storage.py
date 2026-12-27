from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

import book.wish_list


class IWishListStorage(Protocol):
    def get_wish_list(self, user_id: int, name: str) -> book.wish_list.WishList: ...

    def find(self, user_id: int, name: str) -> Iterable[book.wish_list.WishList]: ...

    def save(self, wish_list: book.wish_list.WishList) -> None: ...

    def delete(self, wish_list: book.wish_list.WishList) -> None: ...
