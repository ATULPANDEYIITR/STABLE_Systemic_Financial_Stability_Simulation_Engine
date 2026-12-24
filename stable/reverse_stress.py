"""Reverse stress search for minimum asset shock to reach a systemic target."""

from __future__ import annotations

import math
from dataclasses import replace

from .engine import run_stress_test
from .models import FinancialNetwork, StressScenario


def run_reverse_stress(
    network: FinancialNetwork,
    scenario: StressScenario,
    *,
    target_defaulted_institutions: int | None = None,
    target_system_loss_to_assets: float | None = None,
    max_asset_loss_rate: float = 0.95,
    tolerance: float = 0.0001,
    max_iterations: int = 40,
) -> dict:
    """Find the smallest asset-loss rate reaching exactly one configured target.

    The search relies on monotonicity of this model: increasing asset-price
    severity cannot improve equity or reduce deterministic modeled losses.
    Other scenario assumptions and the network remain fixed.
    """
    if (target_defaulted_institutions is None) == (target_system_loss_to_assets is None):
        raise ValueError("provide exactly one reverse-stress target")
    if target_defaulted_institutions is not None:
        if (
            isinstance(target_defaulted_institutions, bool)
            or not isinstance(target_defaulted_institutions, int)
            or not 1 <= target_defaulted_institutions <= len(network.banks)
        ):
            raise ValueError("target_defaulted_institutions must be an integer from 1 to the network size")
    if target_system_loss_to_assets is not None:
        if (
            isinstance(target_system_loss_to_assets, bool)
            or not isinstance(target_system_loss_to_assets, (int, float))
            or not math.isfinite(float(target_system_loss_to_assets))
            or not 0.0 < float(target_system_loss_to_assets) <= 10.0
        ):
            raise ValueError("target_system_loss_to_assets must be greater than 0 and at most 10")
    if (
        isinstance(max_asset_loss_rate, bool)
        or not isinstance(max_asset_loss_rate, (int, float))
        or not math.isfinite(float(max_asset_loss_rate))
        or not 0.0 < float(max_asset_loss_rate) <= 0.95
    ):
        raise ValueError("max_asset_loss_rate must be greater than 0 and at most 0.95")
    if (
        isinstance(tolerance, bool)
        or not isinstance(tolerance, (int, float))
        or not math.isfinite(float(tolerance))
        or not 1e-7 <= float(tolerance) <= 0.05
    ):
        raise ValueError("tolerance must be between 0.0000001 and 0.05")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or not 1 <= max_iterations <= 60:
        raise ValueError("max_iterations must be an integer between 1 and 60")

    def evaluate(asset_loss_rate: float):
        candidate = replace(
            scenario,
            name=f"{scenario.name} / reverse stress",
            asset_loss_rate=asset_loss_rate,
        )
        return run_stress_test(network, candidate)

    def reached(result) -> bool:
        if target_defaulted_institutions is not None:
            return result.defaulted_institutions >= target_defaulted_institutions
        return result.system_loss_to_assets >= float(target_system_loss_to_assets)

    lower = 0.0
    lower_result = evaluate(lower)
    target_description = (
        {"defaulted_institutions": target_defaulted_institutions}
        if target_defaulted_institutions is not None
        else {"system_loss_to_assets": float(target_system_loss_to_assets)}
    )
    if reached(lower_result):
        return {
            "attainable": True,
            "threshold_asset_loss_rate": 0.0,
            "iterations": 0,
            "target": target_description,
            "maximum_asset_loss_rate_tested": float(max_asset_loss_rate),
            "below_threshold": lower_result.to_dict(),
            "at_threshold": lower_result.to_dict(),
        }

    upper = float(max_asset_loss_rate)
    upper_result = evaluate(upper)
    if not reached(upper_result):
        return {
            "attainable": False,
            "threshold_asset_loss_rate": None,
            "iterations": 0,
            "target": target_description,
            "maximum_asset_loss_rate_tested": upper,
            "below_threshold": lower_result.to_dict(),
            "at_threshold": upper_result.to_dict(),
        }

    iterations = 0
    while iterations < max_iterations and upper - lower > tolerance:
        midpoint = (lower + upper) / 2.0
        result = evaluate(midpoint)
        iterations += 1
        if reached(result):
            upper = midpoint
            upper_result = result
        else:
            lower = midpoint
            lower_result = result

    return {
        "attainable": True,
        "threshold_asset_loss_rate": round(upper, 8),
        "iterations": iterations,
        "target": target_description,
        "maximum_asset_loss_rate_tested": float(max_asset_loss_rate),
        "below_threshold": lower_result.to_dict(),
        "at_threshold": upper_result.to_dict(),
    }
