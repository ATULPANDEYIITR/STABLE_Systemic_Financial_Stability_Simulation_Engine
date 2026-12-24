import unittest

from stable.models import Bank, FinancialNetwork
from stable.scenarios import demo_network, scenario_presets
from stable.sensitivity import run_sensitivity_surface


class SensitivitySurfaceTests(unittest.TestCase):
    def setUp(self):
        self.network = demo_network()
        self.scenario = scenario_presets()["adverse"]

    def test_surface_dimensions_and_cell_count(self):
        result = run_sensitivity_surface(
            self.network,
            self.scenario,
            [0.0, 0.05, 0.10],
            [0.0, 0.10, 0.20, 0.30],
        )
        self.assertEqual(result["summary"]["evaluated_cells"], 12)
        self.assertEqual(len(result["rows"]), 3)
        self.assertTrue(all(len(row) == 4 for row in result["rows"]))

    def test_increasing_asset_shock_does_not_reduce_direct_loss(self):
        isolated = FinancialNetwork(
            (
                Bank("a", "A", 100.0, 50.0, 0.0, 1.0),
                Bank("b", "B", 100.0, 50.0, 0.0, 0.8),
            ),
            ((0.0, 0.0), (0.0, 0.0)),
        )
        result = run_sensitivity_surface(
            isolated, self.scenario, [0.0, 0.05, 0.10, 0.20], [0.10, 0.15]
        )
        losses = [row[0]["system_loss_to_assets"] for row in result["rows"]]
        self.assertEqual(losses, sorted(losses))

    def test_increasing_funding_outflow_does_not_reduce_direct_loss(self):
        isolated = FinancialNetwork(
            (
                Bank("a", "A", 100.0, 50.0, 0.0, 1.0),
                Bank("b", "B", 100.0, 50.0, 0.0, 0.8),
            ),
            ((0.0, 0.0), (0.0, 0.0)),
        )
        result = run_sensitivity_surface(
            isolated, self.scenario, [0.10, 0.15], [0.0, 0.05, 0.10, 0.20]
        )
        losses = [cell["system_loss_to_assets"] for cell in result["rows"][0]]
        self.assertEqual(losses, sorted(losses))

    def test_rejects_duplicate_axis_values(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            run_sensitivity_surface(self.network, self.scenario, [0.0, 0.1, 0.1], [0.0, 0.1])

    def test_accepts_maximum_400_cell_grid(self):
        axis = [index / 100 for index in range(20)]
        result = run_sensitivity_surface(self.network, self.scenario, axis, axis)
        self.assertEqual(result["summary"]["evaluated_cells"], 400)

    def test_rejects_axis_over_20_values(self):
        long_axis = [index / 100 for index in range(21)]
        with self.assertRaisesRegex(ValueError, "between 2 and 20"):
            run_sensitivity_surface(self.network, self.scenario, long_axis, [0.0, 0.1])

    def test_rejects_boolean_rates(self):
        with self.assertRaisesRegex(TypeError, "numeric"):
            run_sensitivity_surface(self.network, self.scenario, [0.0, True], [0.0, 0.1])


if __name__ == "__main__":
    unittest.main()
