from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogRecord:
    id: int
    seller_id: int
    name: str


@dataclass(frozen=True)
class CatalogBookRecord:
    catalog_id: int
    book_description_id: int


@dataclass(frozen=True)
class SellerRecord:
    id: int


@dataclass(frozen=True)
class ProfessionalReviewRecord:
    id: int
    book_description_id: int
    reviewer_id: int
    text: str
    status: str
