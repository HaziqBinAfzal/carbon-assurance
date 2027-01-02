import unittest

from decimal import Decimal

from app.services.emissions.calculation import (
    EmissionFactor,
    calculate_emissions,
)


class CalculationTests(unittest.TestCase):

    def setUp(self):
        self.factor = EmissionFactor(
            identifier="TEST",
            scope=2,
            unit="kWh",
            kg_co2e_per_unit=Decimal("0.4"),
            source="Controlled test fixture",
            region="Test",
            year=2027,
            demonstration=True,
        )

    def test_electricity(self):
        result = calculate_emissions(
            100, "kWh", self.factor
        )
        self.assertEqual(
            Decimal(result["kg_co2e"]), Decimal("40")
        )

    def test_tonnes_conversion(self):
        result = calculate_emissions(
            10000, "kWh", self.factor
        )
        self.assertEqual(
            Decimal(result["tonnes_co2e"]), Decimal("4")
        )

    def test_zero(self):
        result = calculate_emissions(
            0, "kWh", self.factor
        )
        self.assertEqual(
            Decimal(result["kg_co2e"]), Decimal("0")
        )

    def test_negative_quantity(self):
        with self.assertRaises(ValueError):
            calculate_emissions(-1, "kWh", self.factor)

    def test_invalid_unit(self):
        with self.assertRaises(ValueError):
            calculate_emissions(100, "litre", self.factor)

    def test_nan(self):
        with self.assertRaises(ValueError):
            calculate_emissions("NaN", "kWh", self.factor)

    def test_infinity(self):
        with self.assertRaises(ValueError):
            calculate_emissions("Infinity", "kWh", self.factor)

    def test_provenance(self):
        result = calculate_emissions(
            100, "kWh", self.factor
        )
        self.assertEqual(
            result["factor_source"],
            "Controlled test fixture",
        )
        self.assertTrue(result["demonstration"])


if __name__ == "__main__":
    unittest.main()
