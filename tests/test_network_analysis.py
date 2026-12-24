import unittest

from stable.models import Bank, FinancialNetwork
from stable.network_analysis import analyze_network
from stable.scenarios import demo_network


class NetworkAnalysisTests(unittest.TestCase):
    def test_demo_network_diagnostics_are_finite_and_ranked(self):
        analysis = analyze_network(demo_network())
        network = analysis["network"]
        institutions = analysis["institutions"]
        self.assertEqual(network["institution_count"], 5)
        self.assertGreater(network["density"], 0.0)
        self.assertLessEqual(network["density"], 1.0)
        self.assertAlmostEqual(sum(item["pagerank"] for item in institutions), 1.0, places=8)
        self.assertEqual(
            institutions,
            sorted(institutions, key=lambda item: item["pagerank"], reverse=True),
        )

    def test_empty_network_has_zero_density_and_hhi(self):
        banks = (Bank("a", "A", 100, 10, 10), Bank("b", "B", 100, 10, 10))
        network = FinancialNetwork(banks, ((0.0, 0.0), (0.0, 0.0)))
        analysis = analyze_network(network)
        self.assertEqual(analysis["network"]["density"], 0.0)
        self.assertEqual(analysis["network"]["borrower_concentration_hhi"], 0.0)
        self.assertAlmostEqual(sum(item["pagerank"] for item in analysis["institutions"]), 1.0)

    def test_hub_borrower_has_incoming_exposure_share(self):
        banks = (
            Bank("a", "A", 100, 20, 20),
            Bank("b", "B", 100, 20, 20),
            Bank("c", "C", 100, 20, 20),
        )
        network = FinancialNetwork(
            banks,
            ((0.0, 10.0, 0.0), (0.0, 0.0, 10.0), (5.0, 0.0, 0.0)),
        )
        analysis = analyze_network(network)
        records = {item["id"]: item for item in analysis["institutions"]}
        self.assertAlmostEqual(records["a"]["incoming_exposure_share"], 1.0 / 5.0)
        self.assertEqual(analysis["network"]["directed_edges"], 3)


if __name__ == "__main__":
    unittest.main()
