"""Тесты каталога авиационных деталей."""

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
    """Создаёт деталь, подставляя переданные значения вместо стандартных."""
    defaults: dict[str, Any] = {
        "id": "part-1",
        "name": "Кронштейн",
        "category": "Крепёж",
        "year": 2015,
        "manufacturer": "Учебный завод",
        "mass_grams": 850,
    }
    defaults.update(overrides)
    return CatalogItem(**defaults)


# Создание и проверка деталей


def test_create_valid_item() -> None:
    item = make_item(id="item-7319")

    assert item.id == "item-7319"
    assert item.name == "Кронштейн"
    assert item.category == "Крепёж"
    assert item.year == 2015
    assert item.manufacturer == "Учебный завод"
    assert item.mass_grams == 850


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
        {"manufacturer": ""},
        {"mass_grams": 0},
        {"mass_grams": -50},
        {"mass_grams": False},
    ],
)
def test_create_invalid_item_rejected(invalid_kwargs: dict[str, Any]) -> None:
    with pytest.raises(InvalidItemError):
        make_item(**invalid_kwargs)


# Добавление, получение и удаление


def test_add_get_and_remove_item() -> None:
    catalog = Catalog()
    item = make_item(id="part-10", category="Крепёж")

    catalog.add(item)
    assert len(catalog) == 1
    assert catalog.get("part-10") == item

    catalog.remove("part-10")
    assert len(catalog) == 0
    assert catalog.find_by_category("Крепёж") == []

    with pytest.raises(ItemNotFoundError):
        catalog.get("part-10")


def test_duplicate_id_rejected() -> None:
    catalog = Catalog()
    catalog.add(make_item(id="dup-1", name="Кронштейн"))

    with pytest.raises(DuplicateIdError):
        catalog.add(make_item(id="dup-1", name="Хомут"))

    assert len(catalog) == 1
    assert catalog.get("dup-1").name == "Кронштейн"


def test_get_and_remove_missing_id_raises() -> None:
    catalog = Catalog()

    with pytest.raises(ItemNotFoundError):
        catalog.get("unknown")

    with pytest.raises(ItemNotFoundError):
        catalog.remove("unknown")


def test_add_non_catalog_item_rejected() -> None:
    catalog = Catalog()

    with pytest.raises(InvalidItemError):
        catalog.add({"id": "part-1"})  # type: ignore[arg-type]


# Поиск и порядок обхода


def test_find_by_category_and_name_case_insensitive() -> None:
    catalog = Catalog()
    valve = make_item(id="1", name="Топливный клапан", category="Арматура")
    check_valve = make_item(id="2", name="Обратный КЛАПАН", category="Арматура")
    bracket = make_item(id="3", name="Кронштейн", category="Крепёж")

    catalog.add(valve)
    catalog.add(check_valve)
    catalog.add(bracket)

    assert catalog.find_by_category("Арматура") == [valve, check_valve]
    assert catalog.find_by_category("Электрика") == []
    assert catalog.find_by_name("клапан") == [valve, check_valve]
    assert catalog.find_by_name("КЛАПАН") == [valve, check_valve]
    assert catalog.find_by_name("кронштейн") == [bracket]
    assert catalog.find_by_name("   ") == []


def test_search_results_do_not_mutate_internal_state() -> None:
    catalog = Catalog()
    item = make_item(id="1", name="Штуцер", category="Арматура")
    catalog.add(item)

    category_result = catalog.find_by_category("Арматура")
    category_result.clear()

    name_result = catalog.find_by_name("штуцер")
    name_result.clear()

    assert len(catalog) == 1
    assert catalog.find_by_category("Арматура") == [item]
    assert catalog.find_by_name("штуцер") == [item]


def test_container_protocols_and_deterministic_iteration() -> None:
    catalog = Catalog()
    items = [
        make_item(id="part-3", name="Заклёпка"),
        make_item(id="part-1", name="Болт"),
        make_item(id="part-2", name="Гайка"),
    ]
    for item in items:
        catalog.add(item)

    assert len(catalog) == 3
    assert "part-1" in catalog
    assert "part-999" not in catalog
    assert 123 not in catalog

    first_pass = list(catalog)
    second_pass = list(catalog)
    assert first_pass == items
    assert second_pass == first_pass


# Сохранение и загрузка JSON


def test_json_round_trip_preserves_all_fields(tmp_path: Path) -> None:
    file_path = tmp_path / "catalog.json"
    source_catalog = Catalog()
    bracket = make_item(
        id="1", name="Кронштейн", category="Крепёж", year=2001, mass_grams=150
    )
    valve = make_item(
        id="2",
        name="Топливный клапан",
        category="Арматура",
        year=2022,
        mass_grams=420,
    )
    source_catalog.add(bracket)
    source_catalog.add(valve)

    source_catalog.save(file_path)

    loaded_catalog = Catalog()
    loaded_catalog.load(file_path)

    assert list(loaded_catalog) == [bracket, valve]
    assert loaded_catalog.find_by_category("Крепёж") == [bracket]


def test_unsupported_format_version_rejected(tmp_path: Path) -> None:
    file_path = tmp_path / "bad_version.json"
    file_path.write_text(
        json.dumps({"format_version": 2, "items": []}),
        encoding="utf-8",
    )

    catalog = Catalog()
    with pytest.raises(UnsupportedFormatVersionError):
        catalog.load(file_path)


def test_corrupted_json_rejected(tmp_path: Path) -> None:
    bad_syntax = tmp_path / "broken.json"
    bad_syntax.write_text("{ invalid json ", encoding="utf-8")

    catalog = Catalog()
    with pytest.raises(CorruptedDataError):
        catalog.load(bad_syntax)

    missing_version = tmp_path / "no_version.json"
    missing_version.write_text(json.dumps({"items": []}), encoding="utf-8")

    with pytest.raises(CorruptedDataError):
        catalog.load(missing_version)


def test_atomic_load_preserves_state_on_mid_file_error(tmp_path: Path) -> None:
    catalog = Catalog()
    original_item = make_item(
        id="orig-1", name="Исходная деталь", category="Уплотнения"
    )
    catalog.add(original_item)

    # Первая деталь допустима. У второй отрицательная масса.
    file_path = tmp_path / "partial_error.json"
    payload = {
        "format_version": 1,
        "items": [
            make_item(
                id="new-1", name="Новое уплотнение", category="Уплотнения"
            ).to_dict(),
            {
                "id": "new-2",
                "name": "Деталь с неверной массой",
                "category": "Уплотнения",
                "year": 2020,
                "manufacturer": "Учебный завод",
                "mass_grams": -10,
            },
        ],
    }
    file_path.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )

    with pytest.raises(InvalidItemError):
        catalog.load(file_path)

    assert len(catalog) == 1
    assert "orig-1" in catalog
    assert "new-1" not in catalog
    assert catalog.get("orig-1") == original_item
    assert catalog.find_by_category("Уплотнения") == [original_item]


# Индекс по категориям, отмена и представление только для чтения


def test_category_index_consistency_after_multiple_ops() -> None:
    catalog = Catalog()
    bolt = make_item(id="1", name="Болт", category="Крепёж")
    nut = make_item(id="2", name="Гайка", category="Крепёж")
    catalog.add(bolt)
    catalog.add(nut)

    catalog.remove("1")
    assert catalog.find_by_category("Крепёж") == [nut]

    catalog.remove("2")
    assert catalog.find_by_category("Крепёж") == []


def test_undo_last_operation() -> None:
    catalog = Catalog()
    item = make_item(id="u-1", category="Крепёж")

    # Отмена добавления.
    catalog.add(item)
    assert "u-1" in catalog
    catalog.undo()
    assert "u-1" not in catalog
    assert len(catalog) == 0
    assert catalog.find_by_category("Крепёж") == []

    # Отмена удаления.
    catalog.add(item)
    catalog.remove("u-1")
    assert len(catalog) == 0
    catalog.undo()
    assert len(catalog) == 1
    assert catalog.get("u-1") == item
    assert catalog.find_by_category("Крепёж") == [item]

    with pytest.raises(CatalogError):
        catalog.undo()


def test_read_only_view() -> None:
    catalog = Catalog()
    item = make_item(id="ro-1", name="Топливный фильтр", category="Фильтры")
    catalog.add(item)

    view: ReadOnlyCatalog = catalog.read_only()
    assert len(view) == 1
    assert "ro-1" in view
    assert view.get("ro-1") == item
    assert view.find_by_category("Фильтры") == [item]
    assert view.find_by_name("фильтр") == [item]
    assert list(view) == [item]

    assert not hasattr(view, "add")
    assert not hasattr(view, "remove")
    assert not hasattr(view, "undo")