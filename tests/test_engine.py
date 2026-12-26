import unittest

from stable.engine import run_stress_test
from stable.models import Bank, FinancialNetwork, MonteCarloConfig, StressScenario
from stable.monte_carlo import run_monte_carlo
from stable.scenarios import demo_network, scenario_presets


class ModelValidationTests(unittest.TestCase):
    def test_rejects_equity_above_assets(self):
        with self.assertRaisesRegex(ValueError, "equity"):
            Bank("x", "Example", 10, 11, 1)

    def test_rejects_duplicate_ids(self):
        bank = Bank("x", "Example", 10, 2, 1)
        with self.assertRaisesRegex(ValueError, "unique"):
            FinancialNetwork((bank, bank), ((0, 0), (0, 0)))

    def test_rejects_nonzero_self_exposure(self):
        banks = (Bank("a", "A", 100, 10, 10), Bank("b", "B", 100, 10, 10))
        with self.assertRaisesRegex(ValueError, "self-exposures"):
            FinancialNetwork(banks, ((1, 0), (0, 0)))

    def test_rejects_outgoing_exposure_above_assets(self):
        banks = (Bank("a", "A", 10, 2, 1), Bank("b", "B", 100, 10, 10))
        with self.assertRaisesRegex(ValueError, "cannot exceed"):
            FinancialNetwork(banks, ((0, 11), (0, 0)))

    def test_rejects_invalid_monte_carlo_run_count(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 5000"):
            MonteCarloConfig(runs=0)


class StressEngineTests(unittest.TestCase):
    def test_contagion_propagates_once_in_rounds(self):
        banks = (Bank("creditor", "Creditor", 100, 10, 20, 0), Bank("borrower", "Borrower", 20, 5, 10, 1))
        network = FinancialNetwork(banks, ((0, 20), (0, 0)))
        result = run_stress_test(network, StressScenario("Chain", 0.30, 0, 0, 0))
        borrower = next(item for item in result.institutions if item.id == "borrower")
        creditor = next(item for item in result.institutions if item.id == "creditor")
        self.assertTrue(borrower.defaulted)
        self.assertEqual(borrower.failure_round, 0)
        self.assertTrue(creditor.defaulted)
        self.assertEqual(creditor.failure_round, 1)
        self.assertEqual(creditor.contagion_loss, 20.0)
        self.assertEqual(result.defaulted_institutions, 2)

    def test_failed_lender_still_records_later_counterparty_losses(self):
        banks = (
            Bank("a", "Initially failed lender", 100, 10, 10, 1.0),
            Bank("b", "Intermediate lender", 100, 10, 10, 0.0),
            Bank("c", "Initial borrower default", 100, 5, 10, 0.5),
        )
        network = FinancialNetwork(
            banks,
            (
                (0.0, 30.0, 0.0),
                (0.0, 0.0, 20.0),
                (0.0, 0.0, 0.0),
            ),
        )
        result = run_stress_test(
            network,
            StressScenario("Multi-round loss recognition", 0.10, 0.0, 0.0, 0.0),
        )
        institution_a = next(item for item in result.institutions if item.id == "a")
        institution_b = next(item for item in result.institutions if item.id == "b")
        self.assertTrue(institution_a.defaulted)
        self.assertEqual(institution_a.failure_round, 0)
        self.assertEqual(institution_a.contagion_loss, 30.0)
        self.assertTrue(institution_b.defaulted)
        self.assertEqual(institution_b.failure_round, 1)
        self.assertEqual(result.contagion_rounds, 2)
        self.assertEqual(result.total_contagion_losses, 50.0)

    def test_fully_recovered_exposure_does_not_transmit_loss(self):
        banks = (Bank("creditor", "Creditor", 100, 10, 20, 0), Bank("borrower", "Borrower", 20, 5, 10, 1))
        network = FinancialNetwork(banks, ((0, 20), (0, 0)))
        result = run_stress_test(network, StressScenario("Full recovery", 0.30, 0, 1.0, 0))
        creditor = next(item for item in result.institutions if item.id == "creditor")
        self.assertFalse(creditor.defaulted)
        self.assertEqual(creditor.contagion_loss, 0.0)

    def test_liquidity_shortfall_causes_fire_sale_loss(self):
        bank_a = Bank("a", "A", 100, 20, 2)
        bank_b = Bank("b", "B", 100, 20, 20)
        result = run_stress_test(
            FinancialNetwork((bank_a, bank_b), ((0, 0), (0, 0))),
            StressScenario("Liquidity", 0, 0.10, 0.4, 0.5),
        )
        a = next(item for item in result.institutions if item.id == "a")
        self.assertEqual(a.liquidity_shortfall, 8.0)
        self.assertEqual(a.direct_loss, 4.0)

    def test_unknown_multiplier_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown institution"):
            run_stress_test(demo_network(), scenario_presets()["adverse"], {"missing": 1.0})

    def test_seeded_monte_carlo_is_reproducible(self):
        network = demo_network()
        scenario = scenario_presets()["adverse"]
        config = MonteCarloConfig(runs=40, seed=123)
        first = run_monte_carlo(network, scenario, config)
        second = run_monte_carlo(network, scenario, config)
        self.assertEqual(first, second)
        self.assertEqual(first["runs"], 40)
        self.assertEqual(len(first["histogram"]), 10)
        self.assertGreaterEqual(first["cvar_95_system_loss_ratio"], first["var_95_system_loss_ratio"])

    def test_monte_carlo_reports_institution_default_probability_and_expected_loss(self):
        banks = (
            Bank("fragile", "Fragile Bank", 100.0, 10.0, 20.0, 1.0),
            Bank("resilient", "Resilient Bank", 100.0, 10.0, 20.0, 0.0),
        )
        network = FinancialNetwork(banks, ((0.0, 0.0), (0.0, 0.0)))
        result = run_monte_carlo(
            network,
            StressScenario("Institution PD", 0.10, 0.0, 0.4, 0.2),
            MonteCarloConfig(
                runs=10,
                seed=17,
                macro_volatility=0.0,
                idiosyncratic_volatility=0.0,
            ),
        )
        metrics = {item["id"]: item for item in result["institution_metrics"]}
        self.assertEqual(metrics["fragile"]["probability_of_default"], 1.0)
        self.assertEqual(metrics["resilient"]["probability_of_default"], 0.0)
        self.assertEqual(metrics["fragile"]["expected_direct_loss"], 10.0)
        self.assertEqual(metrics["fragile"]["expected_total_loss"], 10.0)
        self.assertEqual(metrics["resilient"]["expected_total_loss"], 0.0)
        self.assertEqual(metrics["fragile"]["probability_of_liquidity_shortfall"], 0.0)

    def test_liquidity_facility_reduces_fire_sale_loss(self):
        banks = (Bank("a", "A", 100, 20, 0), Bank("b", "B", 100, 20, 0))
        network = FinancialNetwork(banks, ((0, 0), (0, 0)))
        scenario = StressScenario(
            "Liquidity backstop", 0.0, 0.20, 0.4, 0.50,
            liquidity_facility_coverage=0.50,
        )
        result = run_stress_test(network, scenario)
        institution = next(item for item in result.institutions if item.id == "a")
        self.assertEqual(institution.liquidity_shortfall, 20.0)
        self.assertEqual(institution.liquidity_facility_support, 10.0)
        self.assertEqual(institution.uncovered_liquidity_shortfall, 10.0)
        self.assertEqual(institution.fire_sale_loss, 5.0)
        self.assertEqual(result.liquidity_facility_support, 20.0)

    def test_reciprocal_netting_reduces_counterparty_loss(self):
        banks = (
            Bank("creditor", "Creditor", 100, 25, 20, 0.0),
            Bank("borrower", "Borrower", 20, 5, 10, 1.0),
        )
        network = FinancialNetwork(banks, ((0.0, 20.0), (5.0, 0.0)))
        gross = run_stress_test(network, StressScenario("Gross", 0.30, 0.0, 0.0, 0.0))
        netted = run_stress_test(
            network,
            StressScenario("Netted", 0.30, 0.0, 0.0, 0.0, netting_effectiveness=1.0),
        )
        gross_creditor = next(item for item in gross.institutions if item.id == "creditor")
        netted_creditor = next(item for item in netted.institutions if item.id == "creditor")
        self.assertEqual(gross_creditor.contagion_loss, 20.0)
        self.assertEqual(netted_creditor.contagion_loss, 15.0)
        self.assertEqual(netted.netting_benefit, 5.0)
        self.assertFalse(netted_creditor.defaulted)

    def test_initial_defaults_do_not_count_as_contagion_rounds(self):
        banks = (Bank("a", "A", 100, 5, 10), Bank("b", "B", 100, 5, 10))
        network = FinancialNetwork(banks, ((0, 0), (0, 0)))
        result = run_stress_test(network, StressScenario("Direct only", 0.10, 0, 0.4, 0))
        self.assertEqual(result.defaulted_institutions, 2)
        self.assertEqual(result.contagion_rounds, 0)

    def test_rejects_non_finite_bank_values(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            Bank("x", "Example", float("inf"), 1, 1)

    def test_rejects_aggregate_assets_without_floating_point_headroom(self):
        banks = (
            Bank("large-a", "Large Bank A", 1e307, 1.0, 0.0),
            Bank("large-b", "Large Bank B", 1e307, 1.0, 0.0),
        )
        with self.assertRaisesRegex(ValueError, "aggregate total_assets"):
            FinancialNetwork(banks, ((0.0, 0.0), (0.0, 0.0)))

    def test_demo_network_is_valid_and_finite(self):
        result = run_stress_test(demo_network(), scenario_presets()["severe"])
        self.assertEqual(result.institution_count, 5)
        self.assertGreaterEqual(result.total_system_losses, 0)
        self.assertTrue(0 <= result.defaulted_asset_share <= 1)


if __name__ == "__main__":
    unittest.main()
