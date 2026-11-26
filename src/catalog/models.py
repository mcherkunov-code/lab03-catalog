"""Предметная модель сущности каталога."""

from dataclasses import asdict, dataclass
from typing import Any

from catalog.exceptions import InvalidItemError


def _validate_non_empty_str(value: Any, field_name: str) -> None:
    """Проверяет, что значение является непустой строкой."""
    if not isinstance(value, str) or not value.strip():
        raise InvalidItemError(f"Поле '{field_name}' должно быть непустой строкой.")


def _validate_int_range(
    value: Any, field_name: str, min_val: int, max_val: int | None = None
) -> None:
    """Проверяет, что значение является целым числом в заданном диапазоне."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise InvalidItemError(f"Поле '{field_name}' должно быть целым числом.")
    if value < min_val:
        raise InvalidItemError(f"Поле '{field_name}' не может быть меньше {min_val}.")
    if max_val is not None and value > max_val:
        raise InvalidItemError(f"Поле '{field_name}' не может быть больше {max_val}.")


@dataclass(frozen=True, slots=True)
class CatalogItem:
    """Сущность каталога: авиационные детали.

    Обязательные общие поля:
        id: Уникальный строковый идентификатор.
        name: Название детали.
        category: Категория детали.
        year: Год выпуска.
    Поля варианта:
        manufacturer: Производитель.
        mass_grams: Масса в граммах.
    """

    id: str
    name: str
    category: str
    year: int
    manufacturer: str
    mass_grams: int

    def __post_init__(self) -> None:
        """Проверка инвариантов сущности при создании."""
        _validate_non_empty_str(self.id, "id")
        _validate_non_empty_str(self.name, "name")
        _validate_non_empty_str(self.category, "category")
        _validate_int_range(self.year, "year", min_val=1450, max_val=2100)

        _validate_non_empty_str(self.manufacturer, "manufacturer")
        _validate_int_range(self.mass_grams, "mass_grams", min_val=1)

    def to_dict(self) -> dict[str, Any]:
        """Преобразует сущность в словарь для сериализации в JSON."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CatalogItem:
        """Создает сущность из словаря с проверкой структуры и инвариантов."""
        if not isinstance(data, dict):
            raise InvalidItemError("Ожидался словарь с данными сущности.")
        try:
            return cls(
                id=data["id"],
                name=data["name"],
                category=data["category"],
                year=data["year"],
                manufacturer=data["manufacturer"],
                mass_grams=data["mass_grams"],
            )
        except KeyError as exc:
            raise InvalidItemError(
                f"Отсутствует обязательное поле сущности: {exc}"
            ) from exc
