import unittest

from app.services.esg.analysis import (
    extract_claims,
    analyze_report,
    compare_claim,
    benchmark,
)


class ESGTests(unittest.TestCase):

    def test_scope_claim(self):
        result = extract_claims(
            "Scope 2 emissions were 30 kg CO2e."
        )

        self.assertEqual(result[0]["scope"], 2)
        self.assertEqual(result[0]["claimed_kg_co2e"], 30)

    def test_tonnes_conversion(self):
        result = extract_claims(
            "Scope 3 emissions were 2 tonnes CO2e."
        )

        self.assertEqual(result[0]["claimed_kg_co2e"], 2000)

    def test_underreporting(self):
        result = compare_claim(30, 40)

        self.assertTrue(result["review_required"])
        self.assertEqual(result["difference_percent"], 25)

    def test_matching(self):
        self.assertFalse(
            compare_claim(40, 40)["review_required"]
        )

    def test_overreporting(self):
        self.assertEqual(
            compare_claim(50, 40)["direction"],
            "overreported",
        )

    def test_missing_evidence(self):
        result = analyze_report(
            "Scope 3 emissions were 50 kg CO2e.",
            {"2": 40},
        )

        self.assertEqual(
            result["claims"][0]["status"],
            "insufficient_evidence",
        )

    def test_no_claims(self):
        result = analyze_report(
            "We care about sustainability.",
            {},
        )

        self.assertEqual(
            result["assessment_status"],
            "no_supported_claims_extracted",
        )

    def test_zero_reference(self):
        self.assertTrue(
            compare_claim(10, 0)["review_required"]
        )

    def test_benchmark(self):
        company = {
            "sector": "Manufacturing",
            "period": "2027",
            "scope": 2,
            "activity_unit": "product",
            "emissions_kg": 150,
            "activity": 100,
        }

        peers = [
            {**company, "emissions_kg": value}
            for value in (80, 100, 120)
        ]

        result = benchmark(company, peers)

        self.assertEqual(
            result["peer_median_intensity"], 1
        )

        self.assertEqual(
            result["difference_from_median_percent"], 50
        )

    def test_incompatible_peer(self):
        company = {
            "sector": "Manufacturing",
            "period": "2027",
            "scope": 2,
            "activity_unit": "product",
            "emissions_kg": 150,
            "activity": 100,
        }

        peers = [
            {**company, "period": "2026"}
            for _ in range(3)
        ]

        with self.assertRaises(ValueError):
            benchmark(company, peers)


if __name__ == "__main__":
    unittest.main()
