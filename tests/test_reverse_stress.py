import unittest

from stable.models import Bank, FinancialNetwork, StressScenario
from stable.reverse_stress import run_reverse_stress


class ReverseStressTests(unittest.TestCase):
    def setUp(self):
        self.network = FinancialNetwork(
            (
                Bank("sensitive", "Sensitive Bank", 100.0, 10.0, 20.0, 1.0),
                Bank("insulated", "Insulated Bank", 100.0, 10.0, 20.0, 0.0),
            ),
            ((0.0, 0.0), (0.0, 0.0)),
        )
        self.scenario = StressScenario("Reverse test", 0.0, 0.0, 0.4, 0.2)

    def test_finds_minimum_shock_for_one_default(self):
        result = run_reverse_stress(
            self.network,
            self.scenario,
            target_defaulted_institutions=1,
            tolerance=0.00001,
        )
        self.assertTrue(result["attainable"])
        self.assertAlmostEqual(result["threshold_asset_loss_rate"], 0.10, delta=0.00002)
        self.assertEqual(result["below_threshold"]["defaulted_institutions"], 0)
        self.assertEqual(result["at_threshold"]["defaulted_institutions"], 1)

    def test_reports_unattainable_target(self):
        result = run_reverse_stress(
            self.network,
            self.scenario,
            target_defaulted_institutions=2,
        )
        self.assertFalse(result["attainable"])
        self.assertIsNone(result["threshold_asset_loss_rate"])

    def test_supports_system_loss_ratio_target(self):
        result = run_reverse_stress(
            self.network,
            self.scenario,
            target_system_loss_to_assets=0.05,
            max_asset_loss_rate=0.50,
        )
        self.assertTrue(result["attainable"])
        self.assertGreaterEqual(
            result["at_threshold"]["system_loss_to_assets"],
            0.05,
        )
        self.assertLess(
            result["below_threshold"]["system_loss_to_assets"],
            0.05,
        )

    def test_requires_exactly_one_target(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            run_reverse_stress(self.network, self.scenario)

    def test_rejects_target_above_network_size(self):
        with self.assertRaisesRegex(ValueError, "network size"):
            run_reverse_stress(
                self.network,
                self.scenario,
                target_defaulted_institutions=3,
            )


if __name__ == "__main__":
    unittest.main()
