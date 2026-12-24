from typing import Protocol

from order.offer import Offer


class IOfferStorage(Protocol):
    def get_offer(self, id: int) -> Offer: ...

    def save(self, offer: Offer) -> None: ...
