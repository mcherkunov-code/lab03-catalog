"""Модульные тесты для пакета каталога объектов."""

import json
from pathlib import Path
from typing import Any

import pytest

from catalog import (
    Catalog,
    CatalogError,
    CatalogItem,
    CorruptedDataError,
    DuplicateIdError,
    InvalidItemError,
    ItemNotFoundError,
    ReadOnlyCatalog,
    UnsupportedFormatVersionError,
)


def make_item(**overrides: Any) -> CatalogItem:
    """Вспомогательная фабрика для создания валидной сущности с возможностью переопределения полей."""
    defaults: dict[str, Any] = {
        "id": "book-1",
        "name": "Язык программирования C",
        "category": "Программирование",
        "year": 2015,
        "author": "Брайан Керниган",
        "pages": 300,
    }
    defaults.update(overrides)
    return CatalogItem(**defaults)


# =====================================================================
# 1. Инварианты сущности (3 балла)
# =====================================================================


def test_create_valid_item() -> None:
    """Допустимая сущность успешно создается и сохраняет все поля."""
    item = make_item()
    assert item.id == "book-1"
    assert item.name == "Язык программирования C"
    assert item.category == "Программирование"
    assert item.year == 2015
    assert item.author == "Брайан Керниган"
    assert item.pages == 300


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {"id": ""},
        {"id": "   "},
        {"id": 123},
        {"name": ""},
        {"name": "  "},
        {"category": ""},
        {"year": 1200},
        {"year": 2500},
        {"year": True},
        {"year": "2020"},
        {"author": ""},
        {"pages": 0},
        {"pages": -50},
        {"pages": False},
    ],
)
def test_create_invalid_item_rejected(invalid_kwargs: dict[str, Any]) -> None:
    """Неверная сущность отклоняется при создании с ошибкой InvalidItemError."""
    with pytest.raises(InvalidItemError):
        make_item(**invalid_kwargs)


# =====================================================================
# 2. Операции каталога, индекс и ошибки (4 балла)
# =====================================================================


def test_add_get_and_remove_item() -> None:
    """Добавление, получение по ID и удаление работают согласованно."""
    catalog = Catalog()
    item = make_item(id="b-10", category="Наука")

    catalog.add(item)
    assert len(catalog) == 1
    assert catalog.get("b-10") == item

    catalog.remove("b-10")
    assert len(catalog) == 0
    assert catalog.find_by_category("Наука") == []
    with pytest.raises(ItemNotFoundError):
        catalog.get("b-10")


def test_duplicate_id_rejected() -> None:
    """Два объекта с одним ID не могут находиться в каталоге."""
    catalog = Catalog()
    catalog.add(make_item(id="dup-1", name="Первая книга"))

    with pytest.raises(DuplicateIdError):
        catalog.add(make_item(id="dup-1", name="Вторая книга с тем же ID"))

    assert len(catalog) == 1
    assert catalog.get("dup-1").name == "Первая книга"


def test_get_and_remove_missing_id_raises() -> None:
    """Запрос или удаление несуществующего ID вызывает ItemNotFoundError."""
    catalog = Catalog()
    with pytest.raises(ItemNotFoundError):
        catalog.get("unknown")

    with pytest.raises(ItemNotFoundError):
        catalog.remove("unknown")


def test_add_non_catalog_item_rejected() -> None:
    """Попытка добавить объект неправильного типа вызывает InvalidItemError."""
    catalog = Catalog()
    with pytest.raises(InvalidItemError):
        catalog.add({"id": "b-1"})  # type: ignore[arg-type]


# =====================================================================
# 3. Поиск и протоколы контейнера (3 балла)
# =====================================================================


def test_find_by_category_and_name_case_insensitive() -> None:
    """Поиск по категории и регистронезависимый поиск по имени работают корректно."""
    catalog = Catalog()
    b1 = make_item(id="1", name="Чистый Python", category="IT")
    b2 = make_item(id="2", name="Изучаем PYTHON глубже", category="IT")
    b3 = make_item(id="3", name="Дюна", category="Фантастика")

    catalog.add(b1)
    catalog.add(b2)
    catalog.add(b3)

    assert catalog.find_by_category("IT") == [b1, b2]
    assert catalog.find_by_category("История") == []

    # Поиск с разным регистром
    assert catalog.find_by_name("python") == [b1, b2]
    assert catalog.find_by_name("PYTHON") == [b1, b2]
    assert catalog.find_by_name("дюна") == [b3]
    assert catalog.find_by_name("   ") == []


def test_search_results_do_not_mutate_internal_state() -> None:
    """Результат поиска нельзя использовать для прямого изменения внутреннего списка."""
    catalog = Catalog()
    item = make_item(id="1", name="Алгоритмы", category="IT")
    catalog.add(item)

    cat_result = catalog.find_by_category("IT")
    cat_result.clear()

    name_result = catalog.find_by_name("алгоритмы")
    name_result.clear()

    # Внутреннее состояние каталога не должно пострадать
    assert len(catalog) == 1
    assert catalog.find_by_category("IT") == [item]
    assert catalog.find_by_name("алгоритмы") == [item]


def test_container_protocols_and_deterministic_iteration() -> None:
    """Протоколы len, contains и двукратная итерация дают документированный порядок."""
    catalog = Catalog()
    items = [
        make_item(id="b-3", name="Третья"),
        make_item(id="b-1", name="Первая"),
        make_item(id="b-2", name="Вторая"),
    ]
    for item in items:
        catalog.add(item)

    assert len(catalog) == 3
    assert "b-1" in catalog
    assert "b-999" not in catalog
    assert 123 not in catalog  # Проверка нестрокового ключа

    first_pass = list(catalog)
    second_pass = list(catalog)
    assert first_pass == items
    assert second_pass == first_pass


# =====================================================================
# 4. JSON round trip, версии и поврежденные файлы (3 балла)
# =====================================================================


def test_json_round_trip_preserves_all_fields(tmp_path: Path) -> None:
    """Сохранение и загрузка (round trip) сохраняют все поля всех объектов."""
    file_path = tmp_path / "catalog.json"
    source_catalog = Catalog()
    b1 = make_item(id="1", name="Книга 1", category="Кат 1", year=2001, pages=150)
    b2 = make_item(id="2", name="Книга 2", category="Кат 2", year=2022, pages=420)
    source_catalog.add(b1)
    source_catalog.add(b2)

    source_catalog.save(file_path)

    loaded_catalog = Catalog()
    loaded_catalog.load(file_path)

    assert list(loaded_catalog) == [b1, b2]
    assert loaded_catalog.find_by_category("Кат 1") == [b1]


def test_unsupported_format_version_rejected(tmp_path: Path) -> None:
    """Неизвестная версия формата отклоняется с UnsupportedFormatVersionError."""
    file_path = tmp_path / "bad_version.json"
    file_path.write_text(
        json.dumps({"format_version": 2, "items": []}),
        encoding="utf-8",
    )

    catalog = Catalog()
    with pytest.raises(UnsupportedFormatVersionError):
        catalog.load(file_path)


def test_corrupted_json_rejected(tmp_path: Path) -> None:
    """Синтаксически битый JSON или неверная структура вызывают CorruptedDataError."""
    bad_syntax = tmp_path / "broken.json"
    bad_syntax.write_text("{ invalid json ", encoding="utf-8")

    catalog = Catalog()
    with pytest.raises(CorruptedDataError):
        catalog.load(bad_syntax)

    missing_version = tmp_path / "no_version.json"
    missing_version.write_text(json.dumps({"items": []}), encoding="utf-8")
    with pytest.raises(CorruptedDataError):
        catalog.load(missing_version)


# =====================================================================
# 5. Атомарность загрузки при ошибке в середине файла (2 балла)
# =====================================================================


def test_atomic_load_preserves_state_on_mid_file_error(tmp_path: Path) -> None:
    """При ошибке в середине файла исходное состояние каталога полностью сохраняется."""
    catalog = Catalog()
    original_item = make_item(id="orig-1", name="Исходная книга", category="База")
    catalog.add(original_item)

    # Файл содержит первую валидную книгу, а вторую — с невалидным числом страниц (-10)
    partially_corrupted_file = tmp_path / "partial_error.json"
    payload = {
        "format_version": 1,
        "items": [
            make_item(id="new-1", name="Новая валидная").to_dict(),
            {
                "id": "new-2",
                "name": "Сломанная книга в середине файла",
                "category": "База",
                "year": 2020,
                "author": "Автор",
                "pages": -10,
            },
        ],
    }
    partially_corrupted_file.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )

    with pytest.raises(InvalidItemError):
        catalog.load(partially_corrupted_file)

    # Каталог должен остаться ровно в том состоянии, в котором был до вызова load()
    assert len(catalog) == 1
    assert "orig-1" in catalog
    assert "new-1" not in catalog
    assert catalog.get("orig-1") == original_item
    assert catalog.find_by_category("База") == [original_item]


# =====================================================================
# 6. Дополнительные задания: индекс категорий, undo и read-only view
# =====================================================================


def test_category_index_consistency_after_multiple_ops() -> None:
    """Неуникальный индекс категорий остается согласованным при добавлениях и удалениях."""
    catalog = Catalog()
    b1 = make_item(id="1", category="Sci-Fi")
    b2 = make_item(id="2", category="Sci-Fi")
    catalog.add(b1)
    catalog.add(b2)

    catalog.remove("1")
    assert catalog.find_by_category("Sci-Fi") == [b2]

    catalog.remove("2")
    assert catalog.find_by_category("Sci-Fi") == []


def test_undo_last_operation() -> None:
    """Метод undo отменяет последнее добавление или удаление и синхронно обновляет индексы."""
    catalog = Catalog()
    item = make_item(id="u-1", category="История")

    # 1. Отмена добавления (undo add)
    catalog.add(item)
    assert "u-1" in catalog
    catalog.undo()
    assert "u-1" not in catalog
    assert len(catalog) == 0
    assert catalog.find_by_category("История") == []

    # 2. Отмена удаления (undo remove)
    catalog.add(item)
    catalog.remove("u-1")
    assert len(catalog) == 0
    catalog.undo()
    assert len(catalog) == 1
    assert catalog.get("u-1") == item
    assert catalog.find_by_category("История") == [item]

    # 3. Повторный вызов undo без новых операций вызывает CatalogError
    with pytest.raises(CatalogError):
        catalog.undo()


def test_read_only_view() -> None:
    """Read-only view позволяет чтение и поиск, но не имеет методов модификации."""
    catalog = Catalog()
    item = make_item(id="ro-1", name="Тестовая книга", category="Тест")
    catalog.add(item)

    view: ReadOnlyCatalog = catalog.read_only()
    assert len(view) == 1
    assert "ro-1" in view
    assert view.get("ro-1") == item
    assert view.find_by_category("Тест") == [item]
    assert view.find_by_name("тестовая") == [item]
    assert list(view) == [item]

    # У представления не должно быть методов изменения каталога
    assert not hasattr(view, "add")
    assert not hasattr(view, "remove")
    assert not hasattr(view, "undo")
