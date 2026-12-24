"""Deterministic balance-sheet stress and network-contagion engine."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from .models import FinancialNetwork, StressScenario


@dataclass(frozen=True, slots=True)
class InstitutionResult:
    id: str
    name: str
    direct_loss: float
    contagion_loss: float
    remaining_equity: float
    liquidity_shortfall: float
    defaulted: bool
    failure_round: int | None


@dataclass(frozen=True, slots=True)
class StressTestResult:
    scenario: str
    institution_count: int
    defaulted_institutions: int
    total_assets: float
    total_initial_equity: float
    total_direct_losses: float
    total_contagion_losses: float
    total_system_losses: float
    system_loss_to_assets: float
    capital_depletion_ratio: float
    defaulted_asset_share: float
    contagion_rounds: int
    institutions: tuple[InstitutionResult, ...]

    def to_dict(self) -> dict:
        return {
            **{key: value for key, value in asdict(self).items() if key != "institutions"},
            "institutions": [asdict(item) for item in self.institutions],
        }


def run_stress_test(
    network: FinancialNetwork,
    scenario: StressScenario,
    institution_multipliers: Mapping[str, float] | None = None,
) -> StressTestResult:
    """Apply direct losses, then propagate counterparty losses in discrete rounds.

    A failed borrower causes its lenders to lose the unrecovered share of their
    recorded exposure. A lender fails when its post-loss equity is non-positive.
    Each borrower is processed exactly once, preventing double counting.
    """
    banks = network.banks
    count = len(banks)
    multipliers = dict(institution_multipliers or {})
    unknown = set(multipliers) - {bank.id for bank in banks}
    if unknown:
        raise ValueError(f"unknown institution multiplier ids: {', '.join(sorted(unknown))}")
    for bank_id, multiplier in multipliers.items():
        if isinstance(multiplier, bool) or not isinstance(multiplier, (int, float)):
            raise TypeError(f"institution multiplier for {bank_id} must be numeric")
        if not math.isfinite(float(multiplier)) or not 0.0 <= float(multiplier) <= 5.0:
            raise ValueError(f"institution multiplier for {bank_id} must be between 0 and 5")

    equity = [bank.equity for bank in banks]
    direct_losses = [0.0] * count
    contagion_losses = [0.0] * count
    liquidity_shortfalls = [0.0] * count
    multipliers_by_index = [float(multipliers.get(bank.id, 1.0)) for bank in banks]

    for index, bank in enumerate(banks):
        multiplier = multipliers_by_index[index]
        market_loss = bank.total_assets * scenario.asset_loss_rate * bank.market_sensitivity * multiplier
        funding_outflow = bank.total_assets * scenario.funding_outflow_rate * multiplier
        shortfall = max(0.0, funding_outflow - bank.liquid_assets)
        fire_sale_loss = shortfall * scenario.fire_sale_haircut
        liquidity_shortfalls[index] = shortfall
        direct_losses[index] = market_loss + fire_sale_loss
        equity[index] -= direct_losses[index]

    failed: set[int] = {index for index, amount in enumerate(equity) if amount <= 1e-12}
    failure_rounds: dict[int, int] = {index: 0 for index in failed}
    current_wave = set(failed)
    contagion_rounds = 0

    while current_wave:
        next_wave: set[int] = set()
        round_has_transmission = False
        for lender_index in range(count):
            if lender_index in failed:
                continue
            newly_triggered_loss = sum(
                network.exposures[lender_index][borrower_index] * (1.0 - scenario.recovery_rate)
                for borrower_index in current_wave
            )
            if newly_triggered_loss <= 0.0:
                continue
            round_has_transmission = True
            contagion_losses[lender_index] += newly_triggered_loss
            equity[lender_index] -= newly_triggered_loss
            if equity[lender_index] <= 1e-12:
                next_wave.add(lender_index)
        if round_has_transmission:
            contagion_rounds += 1
        for index in next_wave:
            failure_rounds[index] = contagion_rounds
        failed.update(next_wave)
        current_wave = next_wave

    institutions = tuple(
        InstitutionResult(
            id=bank.id,
            name=bank.name,
            direct_loss=round(direct_losses[index], 8),
            contagion_loss=round(contagion_losses[index], 8),
            remaining_equity=round(equity[index], 8),
            liquidity_shortfall=round(liquidity_shortfalls[index], 8),
            defaulted=index in failed,
            failure_round=failure_rounds.get(index),
        )
        for index, bank in enumerate(banks)
    )
    total_assets = sum(bank.total_assets for bank in banks)
    initial_equity = sum(bank.equity for bank in banks)
    total_direct = sum(direct_losses)
    total_contagion = sum(contagion_losses)
    total_losses = total_direct + total_contagion
    defaulted_assets = sum(banks[index].total_assets for index in failed)

    return StressTestResult(
        scenario=scenario.name,
        institution_count=count,
        defaulted_institutions=len(failed),
        total_assets=round(total_assets, 8),
        total_initial_equity=round(initial_equity, 8),
        total_direct_losses=round(total_direct, 8),
        total_contagion_losses=round(total_contagion, 8),
        total_system_losses=round(total_losses, 8),
        system_loss_to_assets=round(total_losses / total_assets, 8),
        capital_depletion_ratio=round(total_losses / initial_equity, 8),
        defaulted_asset_share=round(defaulted_assets / total_assets, 8),
        contagion_rounds=contagion_rounds,
        institutions=institutions,
    )
