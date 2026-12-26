"""Validated domain models for the STABLE systemic-risk simulator."""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from typing import Any


def _finite_number(value: Any, field: str, *, minimum: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field} must be a number")
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a finite number") from error
    if not math.isfinite(number) or number < minimum:
        raise ValueError(f"{field} must be finite and at least {minimum}")
    return number


def _rate(value: Any, field: str, *, maximum: float = 1.0) -> float:
    number = _finite_number(value, field)
    if number > maximum:
        raise ValueError(f"{field} must be between 0 and {maximum}")
    return number


@dataclass(frozen=True, slots=True)
class Bank:
    """A stylized financial institution; amounts use one consistent currency unit."""

    id: str
    name: str
    total_assets: float
    equity: float
    liquid_assets: float
    market_sensitivity: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip() or len(self.id) > 64:
            raise ValueError("bank id must be a non-empty string of at most 64 characters")
        if not isinstance(self.name, str) or not self.name.strip() or len(self.name) > 120:
            raise ValueError("bank name must be a non-empty string of at most 120 characters")
        assets = _finite_number(self.total_assets, "total_assets", minimum=0.000001)
        equity = _finite_number(self.equity, "equity", minimum=0.000001)
        liquid = _finite_number(self.liquid_assets, "liquid_assets")
        sensitivity = _finite_number(self.market_sensitivity, "market_sensitivity")
        if equity > assets:
            raise ValueError("equity cannot exceed total_assets")
        if liquid > assets:
            raise ValueError("liquid_assets cannot exceed total_assets")
        if sensitivity > 3.0:
            raise ValueError("market_sensitivity cannot exceed 3")


@dataclass(frozen=True, slots=True)
class FinancialNetwork:
    """Exposure matrix convention: exposures[lender][borrower]."""

    banks: tuple[Bank, ...]
    exposures: tuple[tuple[float, ...], ...]

    def __post_init__(self) -> None:
        count = len(self.banks)
        if not 2 <= count <= 50:
            raise ValueError("the network must contain between 2 and 50 institutions")
        try:
            aggregate_assets = math.fsum(bank.total_assets for bank in self.banks)
        except OverflowError as error:
            raise ValueError(
                "aggregate total_assets exceeds the safe floating-point limit"
            ) from error
        if aggregate_assets > sys.float_info.max / 32.0:
            raise ValueError(
                "aggregate total_assets exceeds the safe floating-point limit"
            )
        ids = [bank.id for bank in self.banks]
        if len(set(ids)) != count:
            raise ValueError("bank ids must be unique")
        if len(self.exposures) != count or any(len(row) != count for row in self.exposures):
            raise ValueError("exposures must be a square matrix matching the number of banks")
        for lender_index, row in enumerate(self.exposures):
            row_total = 0.0
            for borrower_index, amount in enumerate(row):
                exposure = _finite_number(amount, "exposure")
                if lender_index == borrower_index and exposure != 0.0:
                    raise ValueError("self-exposures must be zero")
                row_total += exposure
            if row_total > self.banks[lender_index].total_assets + 1e-9:
                raise ValueError(
                    f"total interbank assets for {self.banks[lender_index].id} "
                    "cannot exceed its total_assets"
                )


@dataclass(frozen=True, slots=True)
class StressScenario:
    name: str
    asset_loss_rate: float
    funding_outflow_rate: float
    recovery_rate: float = 0.4
    fire_sale_haircut: float = 0.2
    liquidity_facility_coverage: float = 0.0
    netting_effectiveness: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip() or len(self.name) > 80:
            raise ValueError("scenario name must be a non-empty string of at most 80 characters")
        _rate(self.asset_loss_rate, "asset_loss_rate", maximum=0.95)
        _rate(self.funding_outflow_rate, "funding_outflow_rate", maximum=0.95)
        _rate(self.recovery_rate, "recovery_rate")
        _rate(self.fire_sale_haircut, "fire_sale_haircut")
        _rate(self.liquidity_facility_coverage, "liquidity_facility_coverage")
        _rate(self.netting_effectiveness, "netting_effectiveness")


@dataclass(frozen=True, slots=True)
class MonteCarloConfig:
    runs: int = 500
    seed: int = 42
    macro_volatility: float = 0.02
    idiosyncratic_volatility: float = 0.015

    def __post_init__(self) -> None:
        if isinstance(self.runs, bool) or not isinstance(self.runs, int) or not 1 <= self.runs <= 5000:
            raise ValueError("runs must be an integer between 1 and 5000")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int) or not 0 <= self.seed <= 2**32 - 1:
            raise ValueError("seed must be an integer between 0 and 4294967295")
        _rate(self.macro_volatility, "macro_volatility", maximum=0.25)
        _rate(self.idiosyncratic_volatility, "idiosyncratic_volatility", maximum=0.25)
