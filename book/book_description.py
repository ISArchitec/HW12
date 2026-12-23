from dataclasses import dataclass


@dataclass(frozen=True)
class BookDescription:
    id: int
    seller_id: int
    title: str | None = None
    author: str | None = None
    category: str | None = None
    cover_file_name: str | None = None
    catalog_id: int | None = None
    actual_offer_id: int | None = None
