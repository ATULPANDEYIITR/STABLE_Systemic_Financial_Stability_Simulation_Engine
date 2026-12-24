"""Request parsing and application service layer."""

from __future__ import annotations

from .engine import run_stress_test
from .models import Bank, FinancialNetwork, MonteCarloConfig, StressScenario
from .monte_carlo import run_monte_carlo
from .scenarios import demo_network, scenario_presets


def demo_payload() -> dict:
    network = demo_network()
    scenario = scenario_presets()["adverse"]
    return {
        "network": {
            "banks": [
                {
                    "id": bank.id,
                    "name": bank.name,
                    "total_assets": bank.total_assets,
                    "equity": bank.equity,
                    "liquid_assets": bank.liquid_assets,
                    "market_sensitivity": bank.market_sensitivity,
                }
                for bank in network.banks
            ],
            "exposures": [list(row) for row in network.exposures],
        },
        "scenario": {
            "name": scenario.name,
            "asset_loss_rate": scenario.asset_loss_rate,
            "funding_outflow_rate": scenario.funding_outflow_rate,
            "recovery_rate": scenario.recovery_rate,
            "fire_sale_haircut": scenario.fire_sale_haircut,
        },
        "monte_carlo": {
            "runs": 500,
            "seed": 42,
            "macro_volatility": 0.02,
            "idiosyncratic_volatility": 0.015,
        },
    }


def _parse_network(payload: dict) -> FinancialNetwork:
    if not isinstance(payload, dict):
        raise ValueError("network must be an object")
    raw_banks = payload.get("banks")
    raw_exposures = payload.get("exposures")
    if not isinstance(raw_banks, list) or not isinstance(raw_exposures, list):
        raise ValueError("network must contain banks and exposures arrays")
    banks = tuple(Bank(**bank) for bank in raw_banks if isinstance(bank, dict))
    if len(banks) != len(raw_banks):
        raise ValueError("each bank must be an object")
    try:
        if any(not isinstance(row, list) for row in raw_exposures):
            raise ValueError("matrix rows must be arrays")
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for row in raw_exposures for value in row):
            raise ValueError("matrix values must be numeric")
        exposures = tuple(tuple(float(value) for value in row) for row in raw_exposures)
    except (OverflowError, TypeError, ValueError) as error:
        raise ValueError("exposures must be a numeric matrix") from error
    return FinancialNetwork(banks, exposures)


def run_payload(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("request body must be a JSON object")
    network = _parse_network(payload.get("network"))
    raw_scenario = payload.get("scenario")
    if not isinstance(raw_scenario, dict):
        raise ValueError("scenario must be an object")
    scenario = StressScenario(**raw_scenario)
    raw_monte_carlo = payload.get("monte_carlo", {})
    if not isinstance(raw_monte_carlo, dict):
        raise ValueError("monte_carlo must be an object")
    config = MonteCarloConfig(**raw_monte_carlo)
    stress = run_stress_test(network, scenario)
    monte_carlo = run_monte_carlo(network, scenario, config)
    return {"stress_test": stress.to_dict(), "monte_carlo": monte_carlo}
