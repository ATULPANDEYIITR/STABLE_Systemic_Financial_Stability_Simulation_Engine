# Data dictionary

All monetary fields use one consistent unit within a network. STABLE does not assign a currency label to synthetic values.

## Institution fields

| Field | Type | Meaning | Validation |
|---|---|---|---|
| id | string | Stable institution identifier | Unique, non-empty, max 64 characters |
| name | string | Display name | Non-empty, max 120 characters |
| total_assets | number | Aggregate assets | Finite and greater than zero |
| equity | number | Initial equity/capital | Finite, positive, no greater than assets |
| liquid_assets | number | Liquidity buffer | Finite, non-negative, no greater than assets |
| market_sensitivity | number | Multiplier on asset-price losses | Finite, 0–3; default 1.0 |

## Network exposure matrix

`exposures` is an N × N matrix. `exposures[i][j]` is lender i's gross asset exposure to borrower j. Values must be finite and non-negative. The diagonal must be zero. For each lender, the row sum may not exceed that lender's total assets.

## Scenario fields

| Field | Type | Meaning | Validation |
|---|---|---|---|
| name | string | Scenario label | Non-empty, max 80 characters |
| asset_loss_rate | number | Proportional asset-price loss | 0–0.95 |
| funding_outflow_rate | number | Proportional funding outflow | 0–0.95 |
| recovery_rate | number | Share of exposure recovered after borrower default | 0–1 |
| fire_sale_haircut | number | Loss fraction on uncovered liquidity shortfall | 0–1 |
| liquidity_facility_coverage | number | Fraction of gross funding shortfall covered by liquidity support | 0–1; default 0 |
| netting_effectiveness | number | Fraction of reciprocal exposure eligible for modeled set-off | 0–1; default 0 |

## Monte Carlo configuration

| Field | Type | Meaning | Validation |
|---|---|---|---|
| runs | integer | Number of simulation runs | 1–5,000 |
| seed | integer | Deterministic pseudorandom seed | 0–4,294,967,295 |
| macro_volatility | number | Standard deviation of common macro factor | 0–0.25 |
| idiosyncratic_volatility | number | Standard deviation of institution factors | 0–0.25 |

## Result fields

The deterministic `stress_test` result includes system and institution-level market losses, fire-sale losses, gross and uncovered liquidity shortfalls, facility support, direct and contagion losses, netting benefit, remaining equity, default state, failure round, system loss-to-assets, capital depletion, defaulted asset share, and contagion rounds.

The `monte_carlo` result includes run count and seed, probability of at least one default, average default count and defaulted asset share, mean system-loss ratio, 95% VaR, 95% CVaR, 99th percentile, minimum/maximum observed ratios, ten histogram bins, and `institution_metrics`. Each institution record reports empirical probability of default, probability of liquidity shortfall, expected direct loss, expected contagion loss, expected total loss, and expected remaining equity over all Monte Carlo runs.

The `network_analysis` result contains network density, edge count, total exposure, average positive exposure, borrower HHI, maximum borrower exposure, and institution-level in/out degree, in/out exposure, concentration HHI, weighted PageRank, incoming exposure share, and directed betweenness centrality.
