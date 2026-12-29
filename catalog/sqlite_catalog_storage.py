import book
from book.book_description import BookDescription
from catalog.catalog import Catalog
from catalog.i_catalog_storage import ICatalogStorage, ISellerStorage, IProfessionalReviewStorage
from catalog.professional_reviewer import ProfessionalReview
from catalog.seller import Seller
from database import catalogs


class SQLiteCatalogStorage(ICatalogStorage, ISellerStorage, IProfessionalReviewStorage):
    def __init__(self, books: book.IBookStorage):
        self._books = books
        catalogs.initialize()

    def get_catalog(self, id: int) -> Catalog | None:
        record = catalogs.get_catalog(id)
        if record is None:
            return None
        book_ids = catalogs.get_catalog_books(id)
        catalog = Catalog(record.id, record.seller_id, record.name, storage=self)
        for book_id in book_ids:
            catalog.add_book(BookDescription(book_id, storage=self._books))
        return catalog

    def save_catalog(self, catalog: Catalog) -> None:
        if catalog.id != 0:
            raise ValueError("Expected a new catalog")
        book_ids = tuple(book.id for book in catalog.get_books())
        record_id = catalogs.save_catalog(0, catalog.seller_id, catalog.name, book_ids)
        catalog.set_id(record_id)

    def catalogs_for_seller(self, seller_id: int) -> tuple[Catalog, ...]:
        result = []
        for record in catalogs.catalogs_for_seller(seller_id):
            catalog = Catalog(record.id, record.seller_id, record.name, storage=self)
            for book_id in catalogs.get_catalog_books(record.id):
                catalog.add_book(BookDescription(book_id, storage=self._books))
            result.append(catalog)
        return tuple(result)

    def get_seller(self, id: int) -> Seller | None:
        if catalogs.get_seller(id) is None:
            return None
        return Seller(id, storage=self)

    def save_seller(self, seller: Seller) -> None:
        if not 0 < seller.id < 2**63:
            raise ValueError("Invalid seller")
        catalogs.save_seller(seller.id)

    def get_review(self, id: int) -> ProfessionalReview | None:
        record = catalogs.get_professional_review(id)
        if record is None:
            return None
        return ProfessionalReview(
            record.id, record.book_description_id, record.reviewer_id, record.text, record.status,
        )

    def save_review(self, review: ProfessionalReview) -> None:
        if review.id != 0:
            raise ValueError("Expected a new review")
        record_id = catalogs.save_professional_review(
            0, review.book_description_id, review.reviewer_id, review.text, review.status,
        )
        review.set_id(record_id)

    def pending_reviews(self, reviewer_id: int) -> tuple[ProfessionalReview, ...]:
        result = []
        for record in catalogs.pending_professional_reviews(reviewer_id):
            result.append(
                ProfessionalReview(
                    record.id, record.book_description_id, record.reviewer_id, record.text, record.status,
                )
            )
        return tuple(result)
