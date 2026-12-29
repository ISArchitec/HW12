from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from catalog.catalog import Catalog
    from catalog.professional_reviewer import ProfessionalReview


class ICatalogStorage(Protocol):
    def get_catalog(self, id: int) -> Catalog | None: ...

    def save_catalog(self, catalog: Catalog) -> None: ...

    def catalogs_for_seller(self, seller_id: int) -> Iterable[Catalog]: ...


class ISellerStorage(Protocol):
    def get_seller(self, id: int) -> Seller | None: ...

    def save_seller(self, seller: Seller) -> None: ...


class IProfessionalReviewStorage(Protocol):
    def get_review(self, id: int) -> ProfessionalReview | None: ...

    def save_review(self, review: ProfessionalReview) -> None: ...

    def pending_reviews(self, reviewer_id: int) -> Iterable[ProfessionalReview]: ...
