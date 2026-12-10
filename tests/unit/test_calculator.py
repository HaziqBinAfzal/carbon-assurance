import pytest

from app.services.emissions.calculator import (
    calculate_tonnes,
    percentage_change,
)


@pytest.mark.parametrize("quantity,factor,expected", [
    (1000000, "0.4", 400),
    (1250000, "0.4", 500),
    (550000, "0.2", 110),
    (600000, "0.2", 120),
    (0, "0.4", 0),
])
def test_calculations(quantity, factor, expected):
    assert calculate_tonnes(quantity, factor) == expected


@pytest.mark.parametrize("quantity,factor", [
    (-1, "0.4"),
    (100, "-0.4"),
    ("NaN", "0.4"),
    ("Infinity", "0.4"),
])
def test_invalid_values(quantity, factor):
    with pytest.raises(ValueError):
        calculate_tonnes(quantity, factor)


def test_percentage_increase():
    assert percentage_change(400, 500) == 25


def test_percentage_decrease():
    assert percentage_change(400, 320) == -20


def test_zero_baseline():
    with pytest.raises(ValueError):
        percentage_change(0, 500)
