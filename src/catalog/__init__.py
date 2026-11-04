"""Пакет управления каталогом объектов."""

from catalog.exceptions import (
    CatalogError,
    CorruptedDataError,
    DuplicateIdError,
    InvalidItemError,
    ItemNotFoundError,
    UnsupportedFormatVersionError,
)

__all__ = [
    "CatalogError",
    "CorruptedDataError",
    "DuplicateIdError",
    "InvalidItemError",
    "ItemNotFoundError",
    "UnsupportedFormatVersionError",
]

