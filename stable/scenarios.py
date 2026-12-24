"""Synthetic demonstration network and transparent scenario presets."""

from __future__ import annotations

from .models import Bank, FinancialNetwork, StressScenario


def demo_network() -> FinancialNetwork:
    """Return a fictional five-bank network; no real institutions are represented."""
    banks = (
        Bank("bank-a", "Northstar Bank", 120.0, 13.0, 18.0, 1.15),
        Bank("bank-b", "Meridian Bank", 100.0, 11.0, 14.0, 1.00),
        Bank("bank-c", "Pioneer Bank", 85.0, 9.0, 12.0, 1.25),
        Bank("bank-d", "Summit Bank", 75.0, 8.0, 11.0, 0.90),
        Bank("bank-e", "Harbor Bank", 65.0, 7.0, 10.0, 1.05),
    )
    # Rows are lenders; columns are borrowers. Amounts are illustrative units.
    exposures = (
        (0.0, 12.0, 5.0, 0.0, 2.0),
        (8.0, 0.0, 10.0, 4.0, 0.0),
        (3.0, 9.0, 0.0, 8.0, 2.0),
        (0.0, 5.0, 6.0, 0.0, 7.0),
        (2.0, 0.0, 4.0, 6.0, 0.0),
    )
    return FinancialNetwork(banks, exposures)


def scenario_presets() -> dict[str, StressScenario]:
    return {
        "baseline": StressScenario("Baseline", 0.025, 0.04, 0.50, 0.12),
        "adverse": StressScenario("Adverse", 0.075, 0.09, 0.35, 0.22),
        "severe": StressScenario("Severe", 0.14, 0.16, 0.20, 0.35),
    }
