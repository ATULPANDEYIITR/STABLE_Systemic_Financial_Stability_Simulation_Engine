"""Deterministic two-factor systemic-risk sensitivity surfaces."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

from .engine import run_stress_test
from .models import FinancialNetwork, StressScenario


def _validated_axis(values: Any, field: str) -> list[float]:
    if not isinstance(values, list) or not 2 <= len(values) <= 20:
        raise ValueError(f"{field} must contain between 2 and 20 shock rates")
    axis = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{field} values must be numeric")
        try:
            number = float(value)
        except (OverflowError, ValueError) as error:
            raise ValueError(f"{field} values must be finite numbers") from error
        if not math.isfinite(number) or not 0.0 <= number <= 0.95:
            raise ValueError(f"{field} values must be finite and between 0 and 0.95")
        axis.append(number)
    if len(set(axis)) != len(axis):
        raise ValueError(f"{field} values must be unique")
    return axis


def run_sensitivity_surface(
    network: FinancialNetwork,
    scenario: StressScenario,
    asset_loss_rates: Any,
    funding_outflow_rates: Any,
) -> dict:
    """Evaluate every point in a bounded asset-shock by funding-outflow grid."""
    asset_axis = _validated_axis(asset_loss_rates, "asset_loss_rates")
    funding_axis = _validated_axis(funding_outflow_rates, "funding_outflow_rates")
    if len(asset_axis) * len(funding_axis) > 400:
        raise ValueError("sensitivity surface cannot exceed 400 cells")

    rows = []
    worst_case = None
    for asset_rate in asset_axis:
        row = []
        for funding_rate in funding_axis:
            candidate = replace(
                scenario,
                name=f"{scenario.name} / sensitivity",
                asset_loss_rate=asset_rate,
                funding_outflow_rate=funding_rate,
            )
            result = run_stress_test(network, candidate)
            cell = {
                "asset_loss_rate": asset_rate,
                "funding_outflow_rate": funding_rate,
                "total_system_losses": result.total_system_losses,
                "system_loss_to_assets": result.system_loss_to_assets,
                "capital_depletion_ratio": result.capital_depletion_ratio,
                "defaulted_institutions": result.defaulted_institutions,
                "defaulted_asset_share": result.defaulted_asset_share,
                "contagion_rounds": result.contagion_rounds,
                "direct_losses": result.total_direct_losses,
                "contagion_losses": result.total_contagion_losses,
            }
            row.append(cell)
            if worst_case is None or (
                cell["system_loss_to_assets"], cell["defaulted_institutions"]
            ) > (
                worst_case["system_loss_to_assets"], worst_case["defaulted_institutions"]
            ):
                worst_case = cell
        rows.append(row)

    return {
        "scenario": scenario.name,
        "axes": {
            "asset_loss_rates": asset_axis,
            "funding_outflow_rates": funding_axis,
            "x_axis": "funding_outflow_rate",
            "y_axis": "asset_loss_rate",
        },
        "rows": rows,
        "summary": {
            "evaluated_cells": len(asset_axis) * len(funding_axis),
            "maximum_system_loss_to_assets": (
                worst_case["system_loss_to_assets"] if worst_case else 0.0
            ),
            "maximum_defaulted_institutions": max(
                (cell["defaulted_institutions"] for row in rows for cell in row),
                default=0,
            ),
            "worst_case": worst_case,
        },
        "methodology": (
            "Deterministic Cartesian grid. Each cell changes only asset-loss and "
            "funding-outflow rates; all other network and scenario assumptions are held fixed."
        ),
    }
