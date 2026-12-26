# Local API reference

The API is served from the same origin as the dashboard. It uses optional shared Bearer-token authentication: when `STABLE_API_TOKEN` is set, simulation endpoints and run-history/audit endpoints require `Authorization: Bearer <token>`. Health, auth-status, and synthetic demo endpoints remain public.

All POST routes require `Content-Type: application/json`. Request bodies are limited to 1 MB. The parser rejects duplicate JSON object members, non-standard `NaN`/`Infinity` constants, and documents nested deeper than 64 levels as `400 invalid_json`.

Calculation POST routes are rate-limited per connecting IP, after any configured Bearer-token check. The default is 30 requests per 60 seconds; configure `STABLE_RATE_LIMIT_REQUESTS` (0–1000) and `STABLE_RATE_LIMIT_WINDOW_SECONDS` (1–86400). Setting the request count to 0 disables this control and is not recommended for network-accessible deployments. A rejected request returns `429 rate_limited` with a `Retry-After` header.

## GET /api/health

Returns service status, version, and SQLite readiness. A degraded storage state returns HTTP 503.

## GET /api/auth/status

Returns whether a Bearer token is required and the active calculation rate-limit policy. The token value is never returned.

## GET /api/runs

Lists saved runs, newest first. Requires authentication when `STABLE_API_TOKEN` is configured.

Query parameters: `limit` (1–100, default 20), `offset` (0–100000, default 0), `type` (one of `simulate`, `compare`, `reverse-stress`, `sensitivity`), and `q` (scenario-name substring, up to 80 characters).

## GET /api/runs/{id}

Returns the saved run summary, original `inputs`, and full `result`. IDs are 32-character lowercase hexadecimal UUID values. Requires authentication when configured.

## GET /api/audit

Returns persisted audit events with `limit` (1–100) and `offset` (0–100000). Requires authentication when configured.

## Saved run responses

Every successful simulation POST response retains its existing fields and adds a `run` object containing the stored run ID, UTC creation time, run type, scenario name, system loss-to-assets ratio, and default count.

The application saves inputs and results transactionally before returning success. If the database write fails, the API returns `503 storage_unavailable` rather than reporting an unpersisted run as complete.

## GET /api/demo

Returns the fictional five-institution demo network, the adverse scenario, and default Monte Carlo settings. The included entities and values are synthetic.

## POST /api/simulate

Runs a deterministic stress test and a seeded Monte Carlo distribution for one scenario.

Example request:

    {
      "network": {
        "banks": [
          {"id": "bank-a", "name": "Example Bank A", "total_assets": 100.0, "equity": 10.0, "liquid_assets": 15.0, "market_sensitivity": 1.0},
          {"id": "bank-b", "name": "Example Bank B", "total_assets": 80.0, "equity": 9.0, "liquid_assets": 12.0, "market_sensitivity": 1.1}
        ],
        "exposures": [[0.0, 12.0], [8.0, 0.0]]
      },
      "scenario": {
        "name": "Adverse",
        "asset_loss_rate": 0.075,
        "funding_outflow_rate": 0.09,
        "recovery_rate": 0.35,
        "fire_sale_haircut": 0.22,
        "liquidity_facility_coverage": 0.25,
        "netting_effectiveness": 0.50
      },
      "monte_carlo": {
        "runs": 500,
        "seed": 42,
        "macro_volatility": 0.02,
        "idiosyncratic_volatility": 0.015
      }
    }

The exposure matrix is lender-by-borrower. Scenario policy fields are optional and default to zero, preserving the behavior of older requests.

The response contains:

- `stress_test`: system and institution-level losses, defaults, liquidity shortfalls, facility support, netting benefit, and contagion rounds.
- `monte_carlo`: loss distribution, probability of any default, mean loss, 95% VaR, 95% CVaR, 99th percentile, histogram, and per-institution default/liquidity probabilities plus expected loss/equity metrics.
- `network_analysis`: density, total interbank exposure, borrower concentration, weighted PageRank, directed betweenness, and institution connectivity.

## POST /api/compare

Runs two to six scenarios against the same network. Each scenario is evaluated deterministically and through Monte Carlo. All Monte Carlo runs use the same seed and configuration, providing common random numbers across scenarios.

Example request:

    {
      "network": {
        "banks": [
          {"id": "bank-a", "name": "Example Bank A", "total_assets": 100.0, "equity": 10.0, "liquid_assets": 15.0, "market_sensitivity": 1.0},
          {"id": "bank-b", "name": "Example Bank B", "total_assets": 80.0, "equity": 9.0, "liquid_assets": 12.0, "market_sensitivity": 1.1}
        ],
        "exposures": [[0.0, 12.0], [8.0, 0.0]]
      },
      "scenarios": [
        {"name": "Baseline", "asset_loss_rate": 0.025, "funding_outflow_rate": 0.04, "recovery_rate": 0.50, "fire_sale_haircut": 0.12},
        {"name": "Adverse", "asset_loss_rate": 0.075, "funding_outflow_rate": 0.09, "recovery_rate": 0.35, "fire_sale_haircut": 0.22},
        {"name": "Adverse + policy", "asset_loss_rate": 0.075, "funding_outflow_rate": 0.09, "recovery_rate": 0.35, "fire_sale_haircut": 0.22, "liquidity_facility_coverage": 0.60, "netting_effectiveness": 0.50}
      ],
      "monte_carlo": {"runs": 500, "seed": 42, "macro_volatility": 0.02, "idiosyncratic_volatility": 0.015}
    }

The first scenario is the comparison reference. The response includes a compact `comparison` array with default counts, loss ratios, VaR/CVaR, contagion rounds, and deltas to the reference, plus the full deterministic and Monte Carlo result for each scenario. Scenario names must be unique.

## POST /api/reverse-stress

Finds the minimum asset-price shock required to reach exactly one selected deterministic target: a default count or a system-loss-to-assets ratio.

Example request:

    {
      "network": {
        "banks": [
          {"id": "bank-a", "name": "Example Bank A", "total_assets": 100.0, "equity": 10.0, "liquid_assets": 15.0, "market_sensitivity": 1.0},
          {"id": "bank-b", "name": "Example Bank B", "total_assets": 80.0, "equity": 9.0, "liquid_assets": 12.0, "market_sensitivity": 1.1}
        ],
        "exposures": [[0.0, 12.0], [8.0, 0.0]]
      },
      "scenario": {
        "name": "Reverse adverse",
        "asset_loss_rate": 0.075,
        "funding_outflow_rate": 0.09,
        "recovery_rate": 0.35,
        "fire_sale_haircut": 0.22,
        "liquidity_facility_coverage": 0.25,
        "netting_effectiveness": 0.50
      },
      "target": {"defaulted_institutions": 2},
      "search": {
        "max_asset_loss_rate": 0.95,
        "tolerance": 0.0001,
        "max_iterations": 40
      }
    }

Use exactly one target field: `defaulted_institutions` (integer from 1 to the network size) or `system_loss_to_assets` (positive ratio up to 10). Search settings are optional and default to a maximum asset shock of 0.95, tolerance 0.0001, and 40 iterations. The search varies only `asset_loss_rate`; all other scenario settings and the network are held fixed.

The response reports `attainable`, the threshold asset-loss rate (or null when unattainable), iteration count, target, and full deterministic outcomes immediately below and at the threshold. An unattainable target is a valid result, not an API error.

## POST /api/sensitivity

Evaluates a deterministic Cartesian grid over asset-price shock and funding-outflow rates while keeping the network, recovery, haircut, liquidity-facility coverage, and netting assumptions fixed.

Example request:

    {
      "network": {
        "banks": [
          {"id": "bank-a", "name": "Example Bank A", "total_assets": 100.0, "equity": 10.0, "liquid_assets": 15.0, "market_sensitivity": 1.0},
          {"id": "bank-b", "name": "Example Bank B", "total_assets": 80.0, "equity": 9.0, "liquid_assets": 12.0, "market_sensitivity": 1.1}
        ],
        "exposures": [[0.0, 12.0], [8.0, 0.0]]
      },
      "scenario": {
        "name": "Sensitivity baseline",
        "asset_loss_rate": 0.075,
        "funding_outflow_rate": 0.09,
        "recovery_rate": 0.35,
        "fire_sale_haircut": 0.22,
        "liquidity_facility_coverage": 0.25,
        "netting_effectiveness": 0.50
      },
      "axes": {
        "asset_loss_rates": [0.0, 0.05, 0.10, 0.20],
        "funding_outflow_rates": [0.0, 0.05, 0.10, 0.20]
      }
    }

Each axis requires 2–20 unique numeric rates between 0 and 0.95. The Cartesian grid may contain no more than 400 cells.

The response contains both axes, a row-major grid (asset-loss rate by row, funding-outflow rate by column), and a summary with evaluated cell count, maximum loss ratio, maximum default count, and the highest-loss cell. Each cell contains total system losses, system loss-to-assets, capital depletion, defaults, defaulted asset share, contagion rounds, and direct/contagion loss components. This endpoint is deterministic and does not return probabilities.

## Validation limits

- Network: 2–50 institutions; unique IDs; square finite non-negative exposure matrix; zero self-exposure; lender row exposure no greater than assets; aggregate total assets no greater than the IEEE-754 maximum finite value divided by 32, preserving headroom for supported scenario multipliers.
- Rates: asset loss and funding outflow 0–0.95; recovery, fire-sale haircut, liquidity-facility coverage, and netting effectiveness 0–1.
- Monte Carlo: 1–5,000 runs; seed 0–4,294,967,295; macro and idiosyncratic volatility 0–0.25.
- Scenario comparison: 2–6 scenarios per request.
- Body size: at most 1 MB.

## Error responses

- 400 `invalid_json` — request body is not valid UTF-8 JSON.
- 400 `invalid_input` — schema, rate, matrix, institution, or numeric validation failed.
- 413 `invalid_body_size` — body is larger than 1 MB or has an invalid declared length.
- 415 `unsupported_media_type` — request is not `application/json`.
- 422 `calculation_error` — arithmetic calculation failed.
- 404 `not_found` — route does not exist.

Error responses use a JSON object with `error` and `message` fields. Validation occurs before calculations. Successful computation requests are saved transactionally to the configured SQLite database with the original request and complete result before the response is returned. When storage fails, the API returns `503 storage_unavailable`; it does not report an unsaved calculation as successful.

Additional errors:

- 401 `unauthorized` — a configured Bearer token is missing or invalid.
- 429 `rate_limited` — the connecting IP exceeded the calculation request budget; inspect `Retry-After` before retrying.
- 503 `storage_unavailable` — persistent run history or audit storage is unavailable.

Successful POST responses preserve their existing response fields and include a `run` metadata object with the saved run ID and summary metrics. Run-history records are retrieved through `GET /api/runs` and `GET /api/runs/{id}`.
