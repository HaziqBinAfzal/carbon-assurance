"""Deterministic emissions calculations with factor provenance."""

from decimal import Decimal, InvalidOperation
from dataclasses import dataclass


@dataclass(frozen=True)
class EmissionFactor:
    identifier: str
    scope: int
    unit: str
    kg_co2e_per_unit: Decimal
    source: str
    region: str
    year: int
    demonstration: bool


def calculate_emissions(quantity, unit, factor):
    try:
        quantity = Decimal(str(quantity))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid activity quantity") from exc

    if not quantity.is_finite() or quantity < 0:
        raise ValueError("Quantity must be finite and nonnegative")

    if unit != factor.unit:
        raise ValueError("Activity and factor units do not match")

    if (
        not factor.kg_co2e_per_unit.is_finite()
        or factor.kg_co2e_per_unit < 0
    ):
        raise ValueError("Invalid emission factor")

    if factor.scope not in (1, 2):
        raise ValueError("Unsupported scope")

    kilograms = quantity * factor.kg_co2e_per_unit

    return {
        "scope": factor.scope,
        "quantity": str(quantity),
        "unit": unit,
        "factor_id": factor.identifier,
        "factor_value": str(factor.kg_co2e_per_unit),
        "factor_source": factor.source,
        "factor_region": factor.region,
        "factor_year": factor.year,
        "demonstration": factor.demonstration,
        "kg_co2e": str(kilograms),
        "tonnes_co2e": str(kilograms / Decimal("1000")),
    }
