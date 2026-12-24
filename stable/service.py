"""Request parsing and application service layer."""

from __future__ import annotations

from .engine import run_stress_test
from .models import Bank, FinancialNetwork, MonteCarloConfig, StressScenario
from .monte_carlo import run_monte_carlo
from .network_analysis import analyze_network
from .reverse_stress import run_reverse_stress
from .scenarios import demo_network, scenario_presets
from .sensitivity import run_sensitivity_surface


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
        raise TypeError("network must be an object")
    raw_banks = payload.get("banks")
    raw_exposures = payload.get("exposures")
    if not isinstance(raw_banks, list) or not isinstance(raw_exposures, list):
        raise TypeError("network must contain banks and exposures arrays")
    banks = tuple(Bank(**bank) for bank in raw_banks if isinstance(bank, dict))
    if len(banks) != len(raw_banks):
        raise TypeError("each bank must be an object")
    try:
        if any(not isinstance(row, list) for row in raw_exposures):
            raise TypeError("matrix rows must be arrays")
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for row in raw_exposures for value in row):
            raise TypeError("matrix values must be numeric")
        exposures = tuple(tuple(float(value) for value in row) for row in raw_exposures)
    except (OverflowError, TypeError, ValueError) as error:
        raise ValueError("exposures must be a numeric matrix") from error
    return FinancialNetwork(banks, exposures)


def run_payload(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise TypeError("request body must be a JSON object")
    network = _parse_network(payload.get("network"))
    raw_scenario = payload.get("scenario")
    if not isinstance(raw_scenario, dict):
        raise TypeError("scenario must be an object")
    scenario = StressScenario(**raw_scenario)
    raw_monte_carlo = payload.get("monte_carlo", {})
    if not isinstance(raw_monte_carlo, dict):
        raise TypeError("monte_carlo must be an object")
    config = MonteCarloConfig(**raw_monte_carlo)
    stress = run_stress_test(network, scenario)
    monte_carlo = run_monte_carlo(network, scenario, config)
    return {
        "stress_test": stress.to_dict(),
        "monte_carlo": monte_carlo,
        "network_analysis": analyze_network(network),
    }


def compare_payload(payload: dict) -> dict:
    """Compare two to six scenarios using matched Monte Carlo random seeds."""
    if not isinstance(payload, dict):
        raise TypeError("comparison request must be a JSON object")
    network = _parse_network(payload.get("network"))
    raw_scenarios = payload.get("scenarios")
    if not isinstance(raw_scenarios, list) or not 2 <= len(raw_scenarios) <= 6:
        raise ValueError("scenarios must contain between 2 and 6 scenario objects")
    scenarios = []
    names = set()
    for raw_scenario in raw_scenarios:
        if not isinstance(raw_scenario, dict):
            raise TypeError("each comparison scenario must be an object")
        scenario = StressScenario(**raw_scenario)
        if scenario.name in names:
            raise ValueError("comparison scenario names must be unique")
        names.add(scenario.name)
        scenarios.append(scenario)

    raw_config = payload.get("monte_carlo", {})
    if not isinstance(raw_config, dict):
        raise TypeError("monte_carlo must be an object")
    config = MonteCarloConfig(**raw_config)
    results = []
    for scenario in scenarios:
        stress = run_stress_test(network, scenario)
        monte_carlo = run_monte_carlo(network, scenario, config)
        results.append(
            {
                "scenario": scenario.name,
                "stress_test": stress.to_dict(),
                "monte_carlo": monte_carlo,
            }
        )

    reference = results[0]
    reference_stress = reference["stress_test"]
    reference_mc = reference["monte_carlo"]
    comparison = []
    for result in results:
        stress = result["stress_test"]
        monte_carlo = result["monte_carlo"]
        comparison.append(
            {
                "scenario": result["scenario"],
                "defaulted_institutions": stress["defaulted_institutions"],
                "defaulted_asset_share": stress["defaulted_asset_share"],
                "system_loss_to_assets": stress["system_loss_to_assets"],
                "contagion_rounds": stress["contagion_rounds"],
                "var_95_system_loss_ratio": monte_carlo["var_95_system_loss_ratio"],
                "cvar_95_system_loss_ratio": monte_carlo["cvar_95_system_loss_ratio"],
                "delta_loss_to_reference": round(
                    stress["system_loss_to_assets"] - reference_stress["system_loss_to_assets"], 8
                ),
                "delta_cvar_to_reference": round(
                    monte_carlo["cvar_95_system_loss_ratio"] - reference_mc["cvar_95_system_loss_ratio"], 8
                ),
            }
        )

    return {
        "reference_scenario": reference["scenario"],
        "monte_carlo": {
            "runs": config.runs,
            "seed": config.seed,
            "common_random_numbers": True,
        },
        "comparison": comparison,
        "results": results,
    }


def reverse_stress_payload(payload: dict) -> dict:
    """Run a bisection search for the minimum shock that reaches a target."""
    if not isinstance(payload, dict):
        raise TypeError("reverse-stress request must be a JSON object")
    network = _parse_network(payload.get("network"))
    raw_scenario = payload.get("scenario")
    if not isinstance(raw_scenario, dict):
        raise TypeError("scenario must be an object")
    scenario = StressScenario(**raw_scenario)
    raw_target = payload.get("target")
    if not isinstance(raw_target, dict):
        raise TypeError("target must be an object")
    if len(raw_target) != 1:
        raise ValueError("target must contain exactly one target field")
    raw_search = payload.get("search", {})
    if not isinstance(raw_search, dict):
        raise TypeError("search must be an object")
    result = run_reverse_stress(
        network,
        scenario,
        target_defaulted_institutions=raw_target.get("defaulted_institutions"),
        target_system_loss_to_assets=raw_target.get("system_loss_to_assets"),
        max_asset_loss_rate=raw_search.get("max_asset_loss_rate", 0.95),
        tolerance=raw_search.get("tolerance", 0.0001),
        max_iterations=raw_search.get("max_iterations", 40),
    )
    return {"scenario": scenario.name, "reverse_stress": result}



def sensitivity_payload(payload: dict) -> dict:
    """Evaluate a bounded two-axis deterministic sensitivity grid."""
    if not isinstance(payload, dict):
        raise TypeError("sensitivity request must be a JSON object")
    network = _parse_network(payload.get("network"))
    raw_scenario = payload.get("scenario")
    if not isinstance(raw_scenario, dict):
        raise TypeError("scenario must be an object")
    scenario = StressScenario(**raw_scenario)
    raw_axes = payload.get("axes")
    if not isinstance(raw_axes, dict):
        raise TypeError("axes must be an object")
    return run_sensitivity_surface(
        network,
        scenario,
        raw_axes.get("asset_loss_rates"),
        raw_axes.get("funding_outflow_rates"),
    )
