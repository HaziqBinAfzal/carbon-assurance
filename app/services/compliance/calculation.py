"""Shared emissions calculation and numeric validation."""

from decimal import Decimal, localcontext

TOLERANCE = Decimal("0.00000001")


def number(value):
    if isinstance(value, bool):
        raise ValueError("Boolean is not a numeric measurement")

    result = Decimal(str(value))

    if not result.is_finite() or not 0 <= result <= Decimal("1e24"):
        raise ValueError("Invalid numeric evidence")

    return result


def calculate_emissions(quantity, factor):
    with localcontext() as context:
        context.prec = 60

        return (
            number(quantity)
            * number(factor)
            / Decimal("1000")
        )
