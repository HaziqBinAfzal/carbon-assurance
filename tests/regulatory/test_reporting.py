import unittest

from app.services.regulatory.reporting import generate_report


class ReportingTests(unittest.TestCase):

    def setUp(self):
        self.document = {
            "hours": 24,
            "measurements": [
                {"scope": 1, "kg_co2e": "26.8"},
                {"scope": 2, "kg_co2e": "40"},
            ],
        }

    def report(self, framework="GHG_PROTOCOL"):
        return generate_report(
            framework,
            "test-evidence",
            "a" * 64,
            self.document,
        )

    def test_total(self):
        self.assertEqual(
            self.report()["recorded_total_kg_co2e"],
            "66.8",
        )

    def test_missing_scope(self):
        scope3 = self.report()["emissions_inventory"][2]

        self.assertIsNone(scope3["kg_co2e"])
        self.assertEqual(scope3["status"], "missing_evidence")

    def test_no_false_compliance(self):
        report = self.report()

        self.assertEqual(
            report["compliance_status"], "not_determined"
        )

        self.assertFalse(report["assurance_granted"])

    def test_tonnes(self):
        self.assertEqual(
            self.report()["emissions_inventory"][1]["tonnes_co2e"],
            "0.04",
        )

    def test_tcfd_sections(self):
        self.assertEqual(
            set(self.report("TCFD")["disclosure_sections"]),
            {
                "governance",
                "strategy",
                "risk_management",
                "metrics_and_targets",
            },
        )

    def test_empty_inventory(self):
        self.document["measurements"] = []

        with self.assertRaises(ValueError):
            self.report()

    def test_invalid_emissions(self):
        self.document["measurements"][0]["kg_co2e"] = "-10"

        with self.assertRaises(ValueError):
            self.report()

    def test_invalid_framework(self):
        with self.assertRaises(ValueError):
            self.report("INVALID")


if __name__ == "__main__":
    unittest.main()
