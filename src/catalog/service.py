"""Сервисный слой каталога объектов с индексацией и поиском."""

from collections.abc import Iterator
from pathlib import Path

from catalog.exceptions import (
    DuplicateIdError,
    InvalidItemError,
    ItemNotFoundError,
)
from catalog.models import CatalogItem


class Catalog:
    """Каталог объектов с O(1) индексом по ID и согласованным индексом категорий.

    Порядок итерации детерминирован и соответствует порядку добавления
    элементов в каталог (insertion order).
    """

    def __init__(self) -> None:
        """Инициализирует пустой каталог и словарные индексы."""
        # Основной индекс: item_id -> CatalogItem (обеспечивает O(1) для get/contains)
        self._items: dict[str, CatalogItem] = {}
        # Дополнительный неуникальный индекс: category -> {item_id -> CatalogItem}
        self._by_category: dict[str, dict[str, CatalogItem]] = {}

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

        self._items[item.id] = item
        if item.category not in self._by_category:
            self._by_category[item.category] = {}
        self._by_category[item.category][item.id] = item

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

        item = self._items.pop(item_id)

        # Синхронно очищаем индекс категорий
        category_bucket = self._by_category.get(item.category)
        if category_bucket is not None:
            category_bucket.pop(item_id, None)
            if not category_bucket:
                del self._by_category[item.category]

    def find_by_category(self, category: str) -> list[CatalogItem]:
        """Возвращает новый список объектов указанной категории.

        Возвращается независимая копия списка, поэтому внешние изменения
        результата не влияют на внутреннее состояние каталога.
        """
        if not isinstance(category, str):
            return []
        bucket = self._by_category.get(category, {})
        return list(bucket.values())

    def find_by_name(self, query: str) -> list[CatalogItem]:
        """Регистронезависимый поиск объектов по подстроке названия за O(N).

        Возвращает новый список найденных объектов в порядке их добавления.
        """
        if not isinstance(query, str) or not query.strip():
            return []
        normalized_query = query.strip().casefold()
        return [
            item
            for item in self._items.values()
            if normalized_query in item.name.casefold()
        ]

    def replace_all(self, items: list[CatalogItem]) -> None:
        """Атомарно заменяет содержимое каталога проверенным списком объектов.

        Используется при загрузке из JSON: если в списке есть дубликаты ID
        или неверные объекты, текущий каталог остается без изменений.
        """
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

        # Замена ссылок происходит только после успешной проверки всех элементов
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
