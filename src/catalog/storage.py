"""Модуль сохранения и атомарной загрузки каталога в формате JSON."""

import json
from pathlib import Path

from catalog.exceptions import (
    CorruptedDataError,
    UnsupportedFormatVersionError,
)
from catalog.models import CatalogItem
from catalog.service import Catalog

SUPPORTED_FORMAT_VERSION = 1


def save_catalog(catalog: Catalog, file_path: str | Path) -> None:
    """Сохраняет содержимое каталога в JSON-файл с указанием версии формата."""
    path = Path(file_path)
    payload = {
        "format_version": SUPPORTED_FORMAT_VERSION,
        "items": [item.to_dict() for item in catalog],
    }
    content = json.dumps(payload, ensure_ascii=False, indent=2)
    path.write_text(content, encoding="utf-8")


def load_catalog(catalog: Catalog, file_path: str | Path) -> None:
    """Атомарно загружает каталог из JSON-файла.

    При любой ошибке чтения, неверной версии формата, поврежденной структуре
    или невалидной сущности в середине файла исходное состояние переданного
    объекта `catalog` остается полностью неизменным.
    """
    path = Path(file_path)
    try:
        raw_text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CorruptedDataError(f"Не удалось прочитать файл '{path}': {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise CorruptedDataError(
            f"Файл '{path}' содержит некорректный JSON: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise CorruptedDataError(
            "Корень JSON-документа должен быть объектом (словарем)."
        )

    if "format_version" not in data:
        raise CorruptedDataError(
            "В JSON-документе отсутствует обязательное поле 'format_version'."
        )

    version = data["format_version"]
    if (
        not isinstance(version, int)
        or isinstance(version, bool)
        or version != SUPPORTED_FORMAT_VERSION
    ):
        raise UnsupportedFormatVersionError(
            f"Неподдерживаемая версия формата: {version!r}. "
            f"Ожидалась версия {SUPPORTED_FORMAT_VERSION}."
        )

    if "items" not in data or not isinstance(data["items"], list):
        raise CorruptedDataError("Поле 'items' отсутствует или не является списком.")

    # Этап 1: Сборка и валидация всех сущностей во временный список без изменения каталога
    parsed_items: list[CatalogItem] = []
    for raw_item in data["items"]:
        if not isinstance(raw_item, dict):
            raise CorruptedDataError(
                "Каждый элемент списка 'items' должен быть JSON-объектом."
            )
        item = CatalogItem.from_dict(raw_item)
        parsed_items.append(item)

    # Этап 2: Атомарная замена данных в каталоге (проверяет дубликаты ID перед заменой)
    catalog.replace_all(parsed_items)
