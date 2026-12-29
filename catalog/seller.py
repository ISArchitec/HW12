from __future__ import annotations

from typing import TYPE_CHECKING

from catalog.catalog import Catalog

if TYPE_CHECKING:
    from catalog.i_catalog_storage import ICatalogStorage


class Seller:
    def __init__(self, id: int, *, storage: "catalog.ICatalogStorage | None" = None):
        if not 0 < id < 2**63:
            raise ValueError("Invalid seller ID")
        self._id = id
        self._storage = storage

    @property
    def id(self) -> int:
        return self._id

    def create_catalog_with_name(self, name: str) -> Catalog:
        if self._storage is None:
            raise RuntimeError("Seller has no storage")
        self._storage.save_seller(self)
        catalog = Catalog(0, self._id, name, storage=self._storage)
        self._storage.save_catalog(catalog)
        return catalog
