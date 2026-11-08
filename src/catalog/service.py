"""Сервисный слой каталога объектов с индексацией, поиском, undo и read-only view."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from catalog.exceptions import (
    CatalogError,
    DuplicateIdError,
    InvalidItemError,
    ItemNotFoundError,
)
from catalog.models import CatalogItem


class ReadOnlyCatalog:
    """Представление каталога только для чтения (read-only view).

    Позволяет выполнять поиск, получение по ID и итерацию, но запрещает
    любую модификацию данных (нет методов add, remove, replace_all, undo).
    Отражает актуальное состояние исходного каталога без копирования памяти.
    """

    def __init__(self, catalog: Catalog) -> None:
        """Инициализирует представление поверх существующего каталога."""
        self._catalog = catalog

    def get(self, item_id: str) -> CatalogItem:
        """Возвращает объект по его ID за время O(1)."""
        return self._catalog.get(item_id)

    def find_by_category(self, category: str) -> list[CatalogItem]:
        """Возвращает новый список объектов указанной категории."""
        return self._catalog.find_by_category(category)

    def find_by_name(self, query: str) -> list[CatalogItem]:
        """Регистронезависимый поиск объектов по подстроке названия."""
        return self._catalog.find_by_name(query)

    def __len__(self) -> int:
        """Возвращает количество объектов в каталоге."""
        return len(self._catalog)

    def __iter__(self) -> Iterator[CatalogItem]:
        """Итерация по объектам каталога в порядке добавления."""
        return iter(self._catalog)

    def __contains__(self, item_id: object) -> bool:
        """Проверяет наличие объекта с указанным ID в каталоге за O(1)."""
        return item_id in self._catalog


class Catalog:
    """Каталог объектов с O(1) индексом по ID и согласованным индексом категорий.

    Порядок итерации детерминирован и соответствует порядку добавления
    элементов в каталог (insertion order).
    """

    def __init__(self) -> None:
        """Инициализирует пустой каталог, индексы и слот для отмены операции."""
        # Основной уникальный индекс: item_id -> CatalogItem (O(1))
        self._items: dict[str, CatalogItem] = {}
        # Согласованный неуникальный индекс: category -> {item_id -> CatalogItem}
        self._by_category: dict[str, dict[str, CatalogItem]] = {}
        # Хранит кортеж обратного действия для undo последней операции
        self._last_undo: tuple[str, Any] | None = None

    def _put_internal(self, item: CatalogItem) -> None:
        """Внутреннее добавление объекта во все индексы без записи в undo."""
        self._items[item.id] = item
        if item.category not in self._by_category:
            self._by_category[item.category] = {}
        self._by_category[item.category][item.id] = item

    def _delete_internal(self, item_id: str) -> CatalogItem:
        """Внутреннее удаление объекта из всех индексов без записи в undo."""
        item = self._items.pop(item_id)
        category_bucket = self._by_category.get(item.category)
        if category_bucket is not None:
            category_bucket.pop(item_id, None)
            if not category_bucket:
                del self._by_category[item.category]
        return item

    def add(self, item: CatalogItem) -> None:
        """Добавляет объект в каталог и обновляет все индексы.

        Вызывает:
            InvalidItemError: если передан объект не типа CatalogItem.
            DuplicateIdError: если объект с таким ID уже существует в каталоге.
        """
        if not isinstance(item, CatalogItem):
            raise InvalidItemError(
                "В каталог можно добавлять только экземпляры CatalogItem."
            )
        if item.id in self._items:
            raise DuplicateIdError(
                f"Объект с ID '{item.id}' уже существует в каталоге."
            )

        self._put_internal(item)
        # Для отмены добавления нужно будет удалить этот item.id
        self._last_undo = ("remove", item.id)

    def get(self, item_id: str) -> CatalogItem:
        """Возвращает объект по его ID за время O(1).

        Вызывает:
            ItemNotFoundError: если объект с указанным ID не найден.
        """
        try:
            return self._items[item_id]
        except KeyError as exc:
            raise ItemNotFoundError(
                f"Объект с ID '{item_id}' не найден в каталоге."
            ) from exc

    def remove(self, item_id: str) -> None:
        """Удаляет объект по ID и синхронно обновляет все индексы.

        Вызывает:
            ItemNotFoundError: если объект с указанным ID не найден.
        """
        if item_id not in self._items:
            raise ItemNotFoundError(
                f"Невозможно удалить: объект с ID '{item_id}' не найден."
            )

        removed_item = self._delete_internal(item_id)
        # Для отмены удаления нужно будет вернуть удаленный объект обратно
        self._last_undo = ("add", removed_item)

    def undo(self) -> None:
        """Отменяет последнюю успешную операцию модификации (add, remove, replace_all).

        Вызывает:
            CatalogError: если нет доступной операции для отмены.
        """
        if self._last_undo is None:
            raise CatalogError("Нет последней операции для отмены (undo).")

        action, payload = self._last_undo
        self._last_undo = None

        if action == "remove":
            self._delete_internal(payload)
        elif action == "add":
            self._put_internal(payload)
        elif action == "replace":
            self._items, self._by_category = payload

    def read_only(self) -> ReadOnlyCatalog:
        """Возвращает представление каталога только для чтения (read-only view)."""
        return ReadOnlyCatalog(self)

    def find_by_category(self, category: str) -> list[CatalogItem]:
        """Возвращает новый список объектов указанной категории за O(K) по индексу."""
        if not isinstance(category, str):
            return []
        bucket = self._by_category.get(category, {})
        return list(bucket.values())

    def find_by_name(self, query: str) -> list[CatalogItem]:
        """Регистронезависимый поиск объектов по подстроке названия за O(N)."""
        if not isinstance(query, str) or not query.strip():
            return []
        normalized_query = query.strip().casefold()
        return [
            item
            for item in self._items.values()
            if normalized_query in item.name.casefold()
        ]

    def replace_all(self, items: list[CatalogItem]) -> None:
        """Атомарно заменяет содержимое каталога проверенным списком объектов."""
        new_items: dict[str, CatalogItem] = {}
        new_by_category: dict[str, dict[str, CatalogItem]] = {}

        for item in items:
            if not isinstance(item, CatalogItem):
                raise InvalidItemError(
                    "Ожидался экземпляр CatalogItem при наполнении каталога."
                )
            if item.id in new_items:
                raise DuplicateIdError(
                    f"Обнаружен дубликат ID '{item.id}' во входных данных."
                )
            new_items[item.id] = item
            if item.category not in new_by_category:
                new_by_category[item.category] = {}
            new_by_category[item.category][item.id] = item

        # Сохраняем прежние словари для возможности undo после load()
        self._last_undo = ("replace", (self._items, self._by_category))
        self._items = new_items
        self._by_category = new_by_category

    def __len__(self) -> int:
        """Возвращает количество объектов в каталоге."""
        return len(self._items)

    def __iter__(self) -> Iterator[CatalogItem]:
        """Итерация по объектам каталога в детерминированном порядке добавления."""
        return iter(list(self._items.values()))

    def __contains__(self, item_id: object) -> bool:
        """Проверяет наличие объекта с указанным ID в каталоге за O(1)."""
        if not isinstance(item_id, str):
            return False
        return item_id in self._items

    def save(self, file_path: str | Path) -> None:
        """Сохраняет каталог в JSON-файл."""
        from catalog.storage import save_catalog

        save_catalog(self, file_path)

    def load(self, file_path: str | Path) -> None:
        """Атомарно загружает состояние каталога из JSON-файла."""
        from catalog.storage import load_catalog

        load_catalog(self, file_path)
