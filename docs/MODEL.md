# Model methodology and assumptions

## Purpose and scope

STABLE is a transparent, stylized systemic-risk framework for exploring balance-sheet shocks, liquidity shortfalls, fire-sale losses, and interbank credit contagion. It also computes structural network diagnostics and compares scenarios under matched Monte Carlo draws. The model is inspectable and reproducible; it is not a forecast or an empirically calibrated prudential model.

## State variables

For each institution i:

- A_i: total assets in one consistent illustrative currency unit.
- E_i: initial equity/capital.
- Q_i: liquid assets available to meet funding outflows.
- s_i: market sensitivity in [0, 3].
- X_ij: gross exposure of lender i to borrower j. Matrix rows are lenders and columns are borrowers.

The network contains 2–50 institutions, unique IDs, finite non-negative exposures, a zero diagonal, and total outgoing interbank exposure no greater than lender total assets.

## Direct market and liquidity loss

Let lambda_A be the asset-loss rate, lambda_F the funding-outflow rate, h the fire-sale haircut, c the liquidity-facility coverage fraction, and m_i an institution multiplier (1 in deterministic analysis):

    market_loss_i       = A_i * lambda_A * s_i * m_i
    gross_shortfall_i   = max(0, A_i * lambda_F * m_i - Q_i)
    facility_support_i  = gross_shortfall_i * c
    uncovered_gap_i     = gross_shortfall_i - facility_support_i
    fire_sale_loss_i    = uncovered_gap_i * h
    direct_loss_i       = market_loss_i + fire_sale_loss_i
    post_direct_equity  = E_i - direct_loss_i

The facility is a stylized liquidity backstop that covers a configured share of the funding gap. Covered liquidity is not treated as an equity injection. The engine does not model facility fees, collateral eligibility, repayment, counterparty failure, or facility capacity beyond the coverage fraction.

## Default and contagion

A bank defaults when post-loss equity is at or below 1e-12. Initial failures are round 0. A failed borrower causes surviving lenders to recognize an unrecovered loss on effective bilateral exposure.

Let eta be netting effectiveness in [0, 1]. The effective claim is:

    nettable_ij = min(X_ij, X_ji)
    X_effective_ij = X_ij - eta * nettable_ij
    contagion_loss_i,k = sum(X_effective_ij * (1 - r) for j in D_k)

where r is the common recovery rate and D_k is the set of newly failed borrowers in round k. This model only offsets reciprocal exposure up to the smaller of the two gross claims; it does not implement legal close-out netting documentation, collateral, or multi-product netting. When eta=0, the engine reproduces gross-exposure contagion. A borrower is processed only in its first default wave, preventing duplicate loss recognition. A lender that crosses the equity threshold joins the next wave only if it has not already defaulted. Previously failed lenders continue to recognize losses on their remaining recorded claims, but they are never added to the default set or counted as a new failure again. This preserves the loss recognition of the full modeled exposure book across later waves.

The reported netting benefit is the reduction in modeled creditor losses relative to gross exposures for the default waves that actually transmit losses.

## System outputs

- Total market losses and fire-sale losses: direct loss components.
- Gross liquidity shortfall: funding gap before facility coverage.
- Liquidity-facility support: modeled funding gap covered by the backstop; not an equity grant.
- Total contagion losses: losses transmitted from defaulted borrowers to all lenders, including previously failed lenders whose remaining claims are impaired.
- Netting benefit: reduction in contagion losses attributable to the configured bilateral set-off.
- System loss / assets: direct plus contagion losses divided by aggregate assets.
- Capital depletion ratio: total modeled losses divided by aggregate initial equity; not capped at 100%.
- Defaulted asset share: assets of failed institutions divided by aggregate assets.
- Contagion rounds: positive-loss transmission rounds after initial direct defaults.

The engine does not add a separate loss merely because an institution defaults. It models the consequences for creditors. The resulting system-loss measure is a stylized gross system loss with the scenario's bilateral netting adjustment.

## Network intelligence diagnostics

Graph edges point from lender to borrower where gross exposure is positive.

- Directed density: number of positive directed edges divided by N(N-1).
- Out-degree: count of counterparties to whom an institution lends.
- In-degree: count of institutions lending to the borrower.
- Outgoing and incoming exposure: gross lender-side assets and borrower-side funding.
- Herfindahl-Hirschman Index (HHI): sum of squared exposure shares; ranges from 0 to 1. It is calculated separately for borrower concentration and each institution's in/out counterparties.
- Weighted PageRank: directed PageRank with exposure-weighted transition probabilities and damping factor 0.85. It highlights borrowers receiving exposure from important lenders.
- Directed betweenness centrality: normalized unweighted Brandes centrality over positive-exposure directed paths.

These diagnostics describe graph position and concentration. They are not a calibrated systemic-importance score, and they do not establish causal contribution to real-world failure.

## Monte Carlo assumptions and scenario comparison

Each run draws a common Gaussian macro factor and institution-specific Gaussian multipliers from the configured pseudorandom seed. The macro factor shifts the asset-loss rate and half-shifts the funding-outflow rate; the institution factor scales market and funding shocks. Inputs are clipped to documented bounds. Distributions are illustrative choices, not fitted market distributions.

Scenario comparison uses the same seed, number of runs, and volatility assumptions for each scenario. This common-random-number design reuses the same sequence of macro and institution draws across scenarios, reducing simulation noise in pairwise differences. The first scenario is the comparison reference. It does not remove all Monte Carlo estimation error.

## Institution-level Monte Carlo metrics

For each institution, the Monte Carlo engine accumulates default events, liquidity-shortfall events, direct losses, contagion losses, and remaining equity across all configured runs. It reports empirical default and liquidity-shortfall frequencies and arithmetic mean loss/equity values. These frequencies are conditional on the configured synthetic scenario distribution and run count; they are not calibrated real-world default probabilities or forecasts.

Institution metrics are sorted by empirical default frequency and then expected total modeled loss. No combined opaque risk score is calculated.

## VaR and CVaR

95% VaR is the linearly interpolated empirical 95th percentile of simulated system-loss-to-assets ratios. 95% CVaR is the arithmetic mean of all observations at or above the VaR threshold. With discrete outcomes or tied values, the tail average may contain more than 5% of observations.

## Calibration and limitations

The bundled network is synthetic. Its assumptions are not derived from named institutions, supervisory returns, or market data. The engine excludes asset-level portfolios, nonlinear market impact, collateral and contractual netting, derivatives, central counterparties, dynamic deleveraging, behavioral responses, resolution actions, public support, cross-border legal constraints, and sovereign/non-bank feedback. It is not a substitute for independent model validation, fit-for-purpose data, calibration, sensitivity analysis, or expert domain review.

Outputs must not be interpreted as forecasts, regulatory capital calculations, investment advice, or an assessment of any real institution.


## Reverse stress testing

Reverse stress testing searches for the smallest absolute asset-loss rate in [0, max_asset_loss_rate] that reaches one selected deterministic condition:

- `defaulted_institutions >= target_defaulted_institutions`, or
- `system_loss_to_assets >= target_system_loss_to_assets`.

The bisection search evaluates the configured network and all non-market scenario assumptions unchanged. It is valid for this model because raising the asset-loss rate cannot increase equity or reduce the deterministic modeled loss; all lender claims continue to recognize impairments in later contagion waves, even after that lender has defaulted. Search stops when the shock interval is within the configured tolerance or the iteration limit is reached. The result includes the state immediately below and at the threshold. When the target is not achieved at the maximum shock, the response explicitly returns `attainable: false` and a null threshold.

This is a model-conditional trigger, not a probability of crisis, a forecast horizon, or a claim about real-world failure likelihood.


## Two-factor sensitivity surface

The sensitivity endpoint evaluates a Cartesian grid of asset-loss rates and funding-outflow rates. For each cell, it replaces only these two rates in the current scenario and runs the deterministic engine. All institution data, exposures, recovery assumptions, fire-sale haircut, liquidity-facility coverage, and netting effectiveness remain unchanged.

The resulting surface reports system loss-to-assets, capital depletion, default count, defaulted asset share, contagion rounds, and the direct/contagion loss decomposition. The highest-loss cell is selected by system loss-to-assets and then default count.

The grid is descriptive and deterministic. It is not a probability surface, confidence interval, or forecast. Monotonicity checks are useful model diagnostics for the specified assumptions; they do not establish that real-world systems respond monotonically under behavioral and policy feedback.
