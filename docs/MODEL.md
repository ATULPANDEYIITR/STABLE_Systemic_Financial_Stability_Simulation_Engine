# Model methodology and assumptions

## Purpose and scope

STABLE implements a transparent stylized model for exploring direct balance-sheet stress, liquidity shortfalls, and interbank credit contagion. The deterministic model is the base calculation. Monte Carlo simulation varies scenario severity to produce an empirical loss distribution. The model is designed to be inspectable and reproducible, not to make institution-specific forecasts.

## State variables

For every institution i:

- A_i: total assets, in a common illustrative currency unit.
- E_i: initial equity/capital.
- Q_i: liquid assets available to meet stressed funding outflows.
- s_i: market sensitivity, constrained to [0, 3].
- X_ij: exposure of lender i to borrower j; rows are lenders and columns are borrowers.

The network requires 2–50 institutions, unique IDs, non-negative finite exposures, a zero diagonal, and aggregate row exposure no greater than the lender's total assets.

## Direct market and liquidity loss

Given asset-loss rate lambda_A, funding-outflow rate lambda_F, recovery rate r, and fire-sale haircut h:

    market_loss_i       = A_i * lambda_A * s_i * m_i
    funding_outflow_i   = A_i * lambda_F * m_i
    liquidity_shortfall = max(0, funding_outflow_i - Q_i)
    fire_sale_loss_i    = liquidity_shortfall * h
    direct_loss_i       = market_loss_i + fire_sale_loss_i
    post_direct_equity  = E_i - direct_loss_i

m_i is 1.0 for deterministic stress and is sampled for institution-specific Monte Carlo variation. A liquidity shortfall is not itself treated as insolvency; only the modeled fire-sale haircut is translated into an equity loss.

## Default and contagion rounds

An institution defaults if post-loss equity is less than or equal to the numerical tolerance 1e-12. Initial defaults are assigned round 0. For each newly failed borrower set D_k, every still-solvent lender absorbs:

    contagion_loss_i,k = sum(X_ij * (1 - r) for j in D_k)
    post_round_equity  = prior_equity - contagion_loss_i,k

A lender whose equity becomes non-positive joins the next default wave. A borrower is processed only in its first default wave; this prevents repeated application of the same exposure loss. A contagion round is counted only when a positive loss is transmitted. Losses to a lender that survives are still recorded.

## System outputs

- Total system losses: sum of modeled direct and contagion losses across lenders.
- System loss / assets: total system losses divided by aggregate institution assets.
- Capital depletion ratio: total system losses divided by initial aggregate equity. The ratio is not capped at 100%.
- Defaulted asset share: assets of failed institutions divided by aggregate system assets.
- Contagion rounds: number of rounds in which positive counterparty losses are transmitted.

The model does not net claims and liabilities across pairs, and it does not add a separate loss for an institution's own default beyond losses transmitted to creditors. The output is a stylized gross-loss measure based on the supplied exposures.

## Monte Carlo assumptions

For each run, a pseudorandom generator initialized with the configured seed draws:

1. A common Gaussian macro factor with mean zero and configured macro volatility.
2. One institution-specific Gaussian severity factor per bank, with mean zero and configured idiosyncratic volatility.

The macro factor is added to the base asset-loss rate. Half of the macro factor is added to the funding-outflow rate. Each institution-specific factor generates a multiplier max(0, 1 + epsilon) capped at 5.0; it scales that institution's market and funding shocks. Stress rates are clipped to [0, 0.95]. These distributions are scenario design choices, not estimated from a market time series.

## VaR and CVaR

The 95% VaR is the linearly interpolated empirical 95th percentile of simulated system-loss-to-assets ratios. The reported 95% CVaR is the arithmetic mean of all simulated observations greater than or equal to that VaR threshold. With a discrete distribution or tied observations, the number included in this tail average can exceed 5% of runs.

## Calibration and limitations

The bundled network is synthetic. Parameter values are selected to demonstrate model behavior and are not taken from named institutions, supervisory returns, or market data. There is no guarantee that scenario outputs match real-world defaults, losses, or contagion pathways.

The engine excludes, among other things, asset-level portfolios, nonlinear market impact, collateral, netting, derivatives, central counterparties, secured funding haircuts beyond the simplified rule, dynamic deleveraging, behavioral responses, resolution actions, government support, cross-border constraints, and feedback from sovereigns or non-bank financial institutions. Recovery is constant across exposures. Institutions are evaluated using one aggregate balance sheet each.

Any research, supervisory, or commercial use requires independent validation, domain review, fit-for-purpose data, calibration, sensitivity analysis, and documented limitations.
