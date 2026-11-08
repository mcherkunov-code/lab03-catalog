"""Пакет управления каталогом объектов."""

from catalog.exceptions import (
    CatalogError,
    CorruptedDataError,
    DuplicateIdError,
    InvalidItemError,
    ItemNotFoundError,
    UnsupportedFormatVersionError,
)
from catalog.models import CatalogItem
from catalog.service import Catalog, ReadOnlyCatalog
from catalog.storage import (
    SUPPORTED_FORMAT_VERSION,
    load_catalog,
    save_catalog,
)

__all__ = [
    "SUPPORTED_FORMAT_VERSION",
    "Catalog",
    "CatalogError",
    "CatalogItem",
    "CorruptedDataError",
    "DuplicateIdError",
    "InvalidItemError",
    "ItemNotFoundError",
    "ReadOnlyCatalog",
    "UnsupportedFormatVersionError",
    "load_catalog",
    "save_catalog",
]
