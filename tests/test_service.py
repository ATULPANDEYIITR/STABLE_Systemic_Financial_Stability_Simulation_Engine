import unittest

from stable.service import (
    compare_payload,
    demo_payload,
    reverse_stress_payload,
    run_payload,
    sensitivity_payload,
)


class ServiceTests(unittest.TestCase):
    def test_demo_payload_runs(self):
        report = run_payload(demo_payload())
        self.assertIn("stress_test", report)
        self.assertIn("monte_carlo", report)
        self.assertEqual(report["monte_carlo"]["runs"], 500)

    def test_simulation_includes_network_diagnostics(self):
        report = run_payload(demo_payload())
        self.assertIn("network_analysis", report)
        self.assertEqual(report["network_analysis"]["network"]["institution_count"], 5)
        self.assertAlmostEqual(
            sum(item["pagerank"] for item in report["network_analysis"]["institutions"]),
            1.0,
            places=8,
        )

    def test_simulation_includes_institution_monte_carlo_metrics(self):
        payload = demo_payload()
        payload["monte_carlo"]["runs"] = 12
        report = run_payload(payload)
        metrics = report["monte_carlo"]["institution_metrics"]
        self.assertEqual(len(metrics), len(payload["network"]["banks"]))
        for metric in metrics:
            self.assertIn("probability_of_default", metric)
            self.assertIn("probability_of_liquidity_shortfall", metric)
            self.assertIn("expected_total_loss", metric)
            self.assertGreaterEqual(metric["probability_of_default"], 0.0)
            self.assertLessEqual(metric["probability_of_default"], 1.0)

    def test_scenario_comparison_uses_matched_seed(self):
        payload = demo_payload()
        payload["scenarios"] = [
            payload["scenario"],
            {
                **payload["scenario"],
                "name": "Liquidity-supported",
                "liquidity_facility_coverage": 0.80,
                "netting_effectiveness": 0.50,
            },
        ]
        payload["monte_carlo"]["runs"] = 10
        report = compare_payload(payload)
        self.assertEqual(report["reference_scenario"], "Adverse")
        self.assertTrue(report["monte_carlo"]["common_random_numbers"])
        self.assertEqual(len(report["comparison"]), 2)
        self.assertEqual(report["comparison"][0]["delta_loss_to_reference"], 0.0)

    def test_comparison_rejects_duplicate_names(self):
        payload = demo_payload()
        payload["scenarios"] = [payload["scenario"], payload["scenario"]]
        with self.assertRaisesRegex(ValueError, "unique"):
            compare_payload(payload)

    def test_reverse_stress_service_finds_target(self):
        payload = demo_payload()
        payload["scenario"] = {
            "name": "Reverse stress baseline",
            "asset_loss_rate": 0.0,
            "funding_outflow_rate": 0.0,
            "recovery_rate": 0.4,
            "fire_sale_haircut": 0.2,
        }
        payload["network"] = {
            "banks": [
                {
                    "id": "sensitive",
                    "name": "Sensitive Bank",
                    "total_assets": 100.0,
                    "equity": 10.0,
                    "liquid_assets": 20.0,
                    "market_sensitivity": 1.0,
                },
                {
                    "id": "insulated",
                    "name": "Insulated Bank",
                    "total_assets": 100.0,
                    "equity": 10.0,
                    "liquid_assets": 20.0,
                    "market_sensitivity": 0.0,
                },
            ],
            "exposures": [[0.0, 0.0], [0.0, 0.0]],
        }
        payload["target"] = {"defaulted_institutions": 1}
        result = reverse_stress_payload(payload)
        self.assertTrue(result["reverse_stress"]["attainable"])
        self.assertEqual(result["reverse_stress"]["target"]["defaulted_institutions"], 1)

    def test_sensitivity_surface_has_expected_dimensions(self):
        payload = demo_payload()
        payload["axes"] = {
            "asset_loss_rates": [0.0, 0.05, 0.10],
            "funding_outflow_rates": [0.0, 0.10, 0.20],
        }
        result = sensitivity_payload(payload)
        self.assertEqual(result["summary"]["evaluated_cells"], 9)
        self.assertEqual(len(result["rows"]), 3)
        self.assertEqual(len(result["rows"][0]), 3)

    def test_sensitivity_rejects_duplicate_axis_values(self):
        payload = demo_payload()
        payload["axes"] = {
            "asset_loss_rates": [0.0, 0.1, 0.1],
            "funding_outflow_rates": [0.0, 0.1],
        }
        with self.assertRaisesRegex(ValueError, "unique"):
            sensitivity_payload(payload)

    def test_invalid_network_type_is_rejected(self):
        with self.assertRaisesRegex(TypeError, "network must be an object"):
            run_payload({"network": [], "scenario": {}})

    def test_boolean_exposure_is_not_accepted(self):
        payload = demo_payload()
        payload["network"]["exposures"][0][1] = True
        with self.assertRaisesRegex(ValueError, "numeric matrix"):
            run_payload(payload)


if __name__ == "__main__":
    unittest.main()
