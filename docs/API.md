# Local API reference

The API is served from the same origin as the dashboard. It has no authentication and is intended for local use only.

## GET /api/health

Returns service status and version.

## GET /api/demo

Returns the synthetic demo network, adverse scenario, and default Monte Carlo configuration. The network is fictional.

## POST /api/simulate

Content type: application/json. Request body limit: 1 MB.

Example request:

    {
      "network": {
        "banks": [
          {
            "id": "bank-a",
            "name": "Example Bank A",
            "total_assets": 100.0,
            "equity": 10.0,
            "liquid_assets": 15.0,
            "market_sensitivity": 1.0
          },
          {
            "id": "bank-b",
            "name": "Example Bank B",
            "total_assets": 80.0,
            "equity": 9.0,
            "liquid_assets": 12.0,
            "market_sensitivity": 1.1
          }
        ],
        "exposures": [
          [0.0, 12.0],
          [8.0, 0.0]
        ]
      },
      "scenario": {
        "name": "Adverse",
        "asset_loss_rate": 0.075,
        "funding_outflow_rate": 0.09,
        "recovery_rate": 0.35,
        "fire_sale_haircut": 0.22
      },
      "monte_carlo": {
        "runs": 500,
        "seed": 42,
        "macro_volatility": 0.02,
        "idiosyncratic_volatility": 0.015
      }
    }

The exposures matrix is lender-by-borrower. The response has two top-level objects: stress_test and monte_carlo. See the model documentation for definitions of all result metrics.

### Validation errors

- 400 invalid_json — request body is not valid UTF-8 JSON.
- 400 invalid_input — schema, rate, matrix, institution, or numeric validation failed.
- 413 invalid_body_size — body is larger than 1 MB or has an invalid declared length.
- 415 unsupported_media_type — request is not application/json.
- 422 calculation_error — arithmetic calculation failed.
- 404 not_found — route does not exist.

Error responses use a JSON object with error and message fields. Validation occurs before calculations. No input data is written to disk by the server.
