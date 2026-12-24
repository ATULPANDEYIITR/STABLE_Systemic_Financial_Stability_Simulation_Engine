"""Reproducible Monte Carlo stress distribution and tail-risk statistics."""

from __future__ import annotations

import random
from dataclasses import replace
from statistics import fmean

from .engine import run_stress_test
from .models import FinancialNetwork, MonteCarloConfig, StressScenario


def _percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def run_monte_carlo(
    network: FinancialNetwork,
    scenario: StressScenario,
    config: MonteCarloConfig,
) -> dict:
    """Run seeded correlated macro and institution-specific severity scenarios.

    The common Gaussian factor shifts market-loss assumptions across all banks;
    a separate institution factor scales each bank's market/funding shock.
    Rates are clipped to [0, 0.95] and institution multipliers to [0, 5].
    These are stylized scenario mechanics, not empirically calibrated forecasts.
    """
    rng = random.Random(config.seed)
    loss_ratios: list[float] = []
    default_counts: list[int] = []
    defaulted_asset_shares: list[float] = []
    institution_accumulators = {
        bank.id: {
            "name": bank.name,
            "defaults": 0,
            "liquidity_shortfalls": 0,
            "direct_loss": 0.0,
            "contagion_loss": 0.0,
            "remaining_equity": 0.0,
        }
        for bank in network.banks
    }

    for _ in range(config.runs):
        macro = rng.gauss(0.0, config.macro_volatility)
        simulated_scenario = replace(
            scenario,
            name=f"{scenario.name} / Monte Carlo",
            asset_loss_rate=min(0.95, max(0.0, scenario.asset_loss_rate + macro)),
            funding_outflow_rate=min(0.95, max(0.0, scenario.funding_outflow_rate + macro * 0.5)),
        )
        multipliers = {
            bank.id: min(5.0, max(0.0, 1.0 + rng.gauss(0.0, config.idiosyncratic_volatility)) )
            for bank in network.banks
        }
        result = run_stress_test(network, simulated_scenario, multipliers)
        loss_ratios.append(result.system_loss_to_assets)
        default_counts.append(result.defaulted_institutions)
        defaulted_asset_shares.append(result.defaulted_asset_share)
        for institution in result.institutions:
            accumulator = institution_accumulators[institution.id]
            accumulator["defaults"] += int(institution.defaulted)
            accumulator["liquidity_shortfalls"] += int(institution.liquidity_shortfall > 0.0)
            accumulator["direct_loss"] += institution.direct_loss
            accumulator["contagion_loss"] += institution.contagion_loss
            accumulator["remaining_equity"] += institution.remaining_equity

    institution_metrics = []
    for bank in network.banks:
        accumulator = institution_accumulators[bank.id]
        expected_direct = accumulator["direct_loss"] / config.runs
        expected_contagion = accumulator["contagion_loss"] / config.runs
        institution_metrics.append(
            {
                "id": bank.id,
                "name": accumulator["name"],
                "probability_of_default": round(accumulator["defaults"] / config.runs, 6),
                "probability_of_liquidity_shortfall": round(
                    accumulator["liquidity_shortfalls"] / config.runs, 6
                ),
                "expected_direct_loss": round(expected_direct, 8),
                "expected_contagion_loss": round(expected_contagion, 8),
                "expected_total_loss": round(expected_direct + expected_contagion, 8),
                "expected_remaining_equity": round(
                    accumulator["remaining_equity"] / config.runs, 8
                ),
            }
        )
    institution_metrics.sort(
        key=lambda item: (
            item["probability_of_default"],
            item["expected_total_loss"],
        ),
        reverse=True,
    )

    var_95 = _percentile(loss_ratios, 0.95)
    tail = [value for value in loss_ratios if value >= var_95]
    histogram = []
    maximum = max(loss_ratios, default=0.0)
    upper_bound = max(maximum, 0.01)
    for index in range(10):
        lower = upper_bound * index / 10
        upper = upper_bound * (index + 1) / 10
        count = sum(lower <= value < upper for value in loss_ratios)
        if index == 9:
            count += sum(value == upper_bound for value in loss_ratios)
        histogram.append({"lower": round(lower, 6), "upper": round(upper, 6), "count": count})

    return {
        "runs": config.runs,
        "seed": config.seed,
        "probability_of_any_default": round(sum(value > 0 for value in default_counts) / config.runs, 6),
        "average_defaulted_institutions": round(fmean(default_counts), 6),
        "average_defaulted_asset_share": round(fmean(defaulted_asset_shares), 6),
        "mean_system_loss_ratio": round(fmean(loss_ratios), 8),
        "var_95_system_loss_ratio": round(var_95, 8),
        "cvar_95_system_loss_ratio": round(fmean(tail), 8) if tail else 0.0,
        "p99_system_loss_ratio": round(_percentile(loss_ratios, 0.99), 8),
        "minimum_system_loss_ratio": round(min(loss_ratios), 8),
        "maximum_system_loss_ratio": round(max(loss_ratios), 8),
        "histogram": histogram,
        "institution_metrics": institution_metrics,
    }
