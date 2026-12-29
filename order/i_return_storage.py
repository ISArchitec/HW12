from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from order.return_ import Return


class IReturnStorage(Protocol):
    def save(self, return_: Return) -> None: ...
