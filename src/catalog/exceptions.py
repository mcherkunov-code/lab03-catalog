"""Иерархия предметных исключений для пакета каталога."""


class CatalogError(Exception):
    """Базовое исключение для всех ошибок каталога."""


class InvalidItemError(CatalogError):
    """Вызывается при нарушении инвариантов сущности при создании."""


class DuplicateIdError(CatalogError):
    """Вызывается при попытке создать проект с уже существующим ID."""


class ItemNotFoundfError(CatalogError):
    """Вызывается, когда объект с указанным ID отсутствует в каталоге."""


class UnsupportedFormatVersionError(CatalogError):
    """Вызывается при попытке загрузить JSON с непподерживаемой версией формата."""


class CorruptedDataError(CatalogError):
    """Вызывается, когда файл хранилища поврежден или имеет неверную структуру."""
