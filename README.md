# STABLE — Systemic Financial Stability Simulation Engine

STABLE is a local-first financial-system stress-testing workbench. It models balance-sheet shocks, liquidity shortfalls, fire-sale losses, interbank counterparty contagion, and uncertainty across seeded Monte Carlo simulations. A responsive dashboard presents the scenario assumptions, loss channels, institution outcomes, exposure network, and tail-risk statistics.

> **Important model boundary:** STABLE is an analytical and educational simulation framework. The bundled institutions and exposures are fictional, all amounts are illustrative units, and the model is not calibrated to supervisory data. Outputs are not forecasts, investment advice, regulatory capital calculations, or a substitute for institution-specific risk models.

## Capabilities

- **Balance-sheet stress:** apply asset-price losses using institution-specific market sensitivities.
- **Liquidity stress and policy backstops:** estimate funding outflows, liquidity-buffer shortfalls, fire-sale losses, and configurable liquidity-facility coverage.
- **Bilateral netting:** reduce reciprocal counterparty claims by a transparent effectiveness parameter before contagion losses are applied.
- **Network intelligence:** calculate weighted PageRank, directed betweenness, in/out degree, exposure concentration HHI, network density, and borrower concentration.
- **Network contagion:** propagate unrecovered interbank exposures from failed borrowers to their lenders in discrete rounds, without processing the same default twice. Later counterparty losses are still recorded on previously defaulted lenders' remaining claims.
- **Scenario comparison:** compare two to six scenarios with matched Monte Carlo seeds and deltas against a reference scenario.
- **Reverse stress testing:** find the minimum asset-price shock that reaches a chosen default-count or system-loss threshold using bounded bisection.
- **Sensitivity analysis:** calculate a bounded two-dimensional shock surface across asset-price and funding-outflow assumptions, with default and loss outputs for each grid cell.
- **Monte Carlo analysis:** use a shared macro factor and institution-specific severity factors to produce reproducible loss distributions, including institution-level empirical default probabilities, liquidity-shortfall probabilities, and expected-loss attribution.
- **Tail-risk measures:** calculate mean loss ratio, 95% VaR, 95% CVaR, 99th percentile, default probability, and a loss histogram.
- **Interactive dashboard:** edit stress assumptions, inspect loss attribution and institution-level outcomes, explore the exposure map, and download a JSON report.
- **Two implementations:** Python is the complete application and API; a C++17 deterministic reference engine provides a native build and test target.
- **No mandatory runtime packages:** the Python application uses the standard library. No paid APIs, external market feeds, trackers, or third-party browser libraries are required.

## Quick start

Requirements: Python 3.11 or newer. A C++17 compiler and CMake 3.20+ are required only for the native reference engine.

    # Start the dashboard (Windows PowerShell, macOS, or Linux)
    python main.py

Open http://127.0.0.1:8765 in your browser.

The dashboard loads a clearly labelled fictional five-institution network and runs an initial adverse scenario. Use the controls to change assumptions and re-run the deterministic and Monte Carlo calculations.

No pip install step is necessary for the runtime. requirements.txt is intentionally dependency-free. The optional pyproject.toml exposes the stable console command when the package is installed in an environment that can provide setuptools:

    python -m pip install --no-build-isolation -e .
    stable simulate --scenario severe --runs 1000 --seed 42 --output report.json

## Command-line usage

    # Run the adverse scenario with 500 simulations
    python main.py simulate

    # Run the severe scenario with 2,000 simulations and a fixed seed
    python main.py simulate --scenario severe --runs 2000 --seed 2026

    # Save a machine-readable report
    python main.py simulate --scenario baseline --runs 1000 --seed 42 --output stable-report.json

    # Start the dashboard on a different local port
    python main.py serve --host 127.0.0.1 --port 9000

    # Equivalent module entry point
    python -m stable simulate --scenario adverse --runs 250

Supported scenario presets are baseline, adverse, and severe. Monte Carlo runs are limited to 1–5,000, and seeds are unsigned 32-bit integers. A fixed seed and identical inputs produce identical Monte Carlo results.

CLI JSON exports include a UTC generation timestamp, application and report-schema versions, the full synthetic network, selected scenario parameters, Monte Carlo settings, deterministic and stochastic results, and network diagnostics. The original top-level `stress_test` and `monte_carlo` keys remain available for existing consumers.

## Model overview

For institution i, the model estimates direct market loss and liquidity-driven fire-sale loss:

    market_loss_i       = A_i * lambda_A * s_i * m_i
    gross_shortfall_i   = max(0, A_i * lambda_F * m_i - Q_i)
    facility_support_i  = c * gross_shortfall_i
    fire_sale_loss_i    = h * (gross_shortfall_i - facility_support_i)
    L_direct_i          = market_loss_i + fire_sale_loss_i

A_i is total assets, lambda_A is the asset-loss rate, s_i is market sensitivity, lambda_F is the funding-outflow rate, m_i is the Monte Carlo institution multiplier (1 in a deterministic run), Q_i is the liquid-asset buffer, h is the fire-sale haircut, and c is the liquidity-facility coverage fraction.

A liquidity facility covers the configured share of the gross funding shortfall before the fire-sale haircut is applied. Bilateral netting reduces each claim by the configured fraction eta of the reciprocal exposure, capped at the smaller claim:

    X_effective_ij = X_ij - eta * min(X_ij, X_ji)

When borrower j defaults, lender i recognizes the unrecovered loss on that effective exposure:

    L_contagion_i,k = sum(X_effective_ij * (1 - r) for j in D_k)

D_k is the set of institutions newly defaulting in the current round and r is the assumed recovery rate. New failures are added to the next round; previously failed lenders still recognize later losses on remaining claims but are not counted as new failures again. The exposure convention is **rows = lenders, columns = borrowers**.

Monte Carlo draws one common Gaussian macro factor per run and independent institution-level Gaussian severity factors. The macro factor shifts the market-loss assumption; half of that shift is applied to the funding-outflow assumption. The institution factor scales each institution's market and funding shocks. Rates are clipped to the supported range. VaR uses linearly interpolated empirical quantiles; CVaR is the mean of simulated loss ratios at or above the 95th-percentile threshold (ties may make the included tail slightly larger than 5%).

The network intelligence panel reports weighted PageRank, directed betweenness, in/out degree, HHI concentration, and network density. These are structural diagnostics, not a calibrated systemic-risk score. Scenario comparison reuses common random draws across scenarios by holding the Monte Carlo seed and configuration constant. Reverse stress search varies asset-loss severity while holding the rest of the current scenario assumptions fixed, and reports unattainable targets explicitly. Institution-level Monte Carlo default and liquidity-shortfall probabilities are empirical frequencies under the selected synthetic scenario distribution; expected losses are simulation averages, not calibrated real-world estimates.

See docs/MODEL.md for the full methodology and docs/DATA_DICTIONARY.md for input definitions.

## Dashboard features and API

The dashboard includes a live scenario editor with liquidity-facility and reciprocal-netting controls, headline stability metrics, market/fire-sale/contagion loss attribution, a Monte Carlo histogram, a directional interbank exposure map, institution-level deterministic impact and Monte Carlo default/expected-loss metrics, network diagnostics, matched-seed scenario comparison, reverse stress testing, and a two-factor sensitivity heatmap. The JSON report export includes the assumptions, simulation results, network diagnostics, institution-level Monte Carlo metrics, the latest scenario comparison, reverse-stress results, and the latest sensitivity surface.

The interface is served by the same Python process as the API:

| Route | Method | Purpose |
|---|---|---|
| / | GET | Dashboard |
| /app.js | GET | Dashboard client |
| /styles.css | GET | Dashboard stylesheet |
| /api/health | GET | Health/status check |
| /api/demo | GET | Synthetic sample network and default assumptions |
| /api/simulate | POST | Run deterministic and Monte Carlo simulations with network diagnostics |
| /api/compare | POST | Compare 2–6 scenarios with matched-seed Monte Carlo results |
| /api/reverse-stress | POST | Find the minimum asset shock for a selected systemic target |
| /api/sensitivity | POST | Evaluate a deterministic asset-shock × funding-outflow grid |

See docs/API.md for the JSON request and response format.

## Testing and quality checks

    # Python lint, compile, and unit/HTTP integration tests
    python -m pip install ruff
    ruff check stable main.py tests
    node --check stable/web/app.js
    python -m compileall -q stable main.py tests
    python -m unittest discover -s tests -v

    # C++17 build and test
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    cmake --build build --parallel
    ctest --test-dir build --output-on-failure
    ./build/stable-cpp

GitHub Actions runs the Python suite on Python 3.11, 3.12, and 3.13, plus a C++17 Release build, CTest, and CLI smoke test. CI configuration is in .github/workflows/ci.yml.

## Configuration

The application reads STABLE_HOST and STABLE_PORT when starting the default server command. Defaults are 127.0.0.1 and 8765. .env.example documents these values for a deployment environment; the Python runtime does not automatically parse .env files.

    # PowerShell
    $env:STABLE_HOST = "127.0.0.1"
    $env:STABLE_PORT = "8765"
    python main.py serve

    # macOS / Linux
    STABLE_HOST=127.0.0.1 STABLE_PORT=8765 python main.py serve

The local API limits request bodies to 1 MB, the network to 50 institutions, and each Monte Carlo request to 5,000 runs. Inputs are validated for finite values, valid rates, matrix dimensions, unique IDs, non-negative exposures, balance-sheet consistency, and aggregate floating-point headroom.

## Persistent history and deployment security

STABLE stores completed stress simulations, scenario comparisons, reverse-stress searches, and sensitivity surfaces in a local SQLite database. Run history supports pagination, run-type filtering, scenario-name search, and retrieval of the original inputs and complete outputs. Creation and viewing activity is recorded in an audit-event table.

The server requires a shared Bearer token for any non-loopback bind; set `STABLE_API_TOKEN` to a unique value of at least 32 characters. Loopback development can run without a token. The dashboard prompts for the token and keeps it only in the current browser tab's session storage. Calculation POSTs are rate-limited to 30 requests per connecting IP per 60 seconds by default, after any configured token check; configure `STABLE_RATE_LIMIT_REQUESTS` and `STABLE_RATE_LIMIT_WINDOW_SECONDS` in the deployment environment. Generate a token with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Create a consistent online database backup with:

```powershell
python main.py backup --output backups/stable-backup.sqlite3
```

For container deployment, the base Compose file persists data in a named volume. The production overlay adds Caddy HTTPS termination and requires `STABLE_DOMAIN` and `STABLE_API_TOKEN` in `.env`:

```powershell
Copy-Item .env.example .env
# Edit .env with a real DNS name and a generated token.
docker compose -f compose.yaml -f compose.production.yaml config
docker compose -f compose.yaml -f compose.production.yaml up --build -d
```

See [Operations](docs/OPERATIONS.md), [API](docs/API.md), [Database](docs/DATABASE.md), and [Security](docs/SECURITY.md) for setup, backups, the persistence schema, API access, and deployment boundaries. The shared token is a single-operator access control, not per-user RBAC; use a managed identity provider for multi-user deployments.

## C++17 reference engine

The C++ implementation is a deterministic reference for the same core direct-loss and contagion mechanics. It intentionally does not duplicate the Python Monte Carlo service or browser application.

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
    cmake --build build --parallel
    ./build/stable-cpp
    ctest --test-dir build --output-on-failure

## Container deployment

Docker and Docker Compose are optional. The container uses a non-root user, a read-only root filesystem, dropped Linux capabilities, and a loopback-only host port mapping by default:

    docker compose -f compose.yaml up --build -d
    # Open http://127.0.0.1:8765
    docker compose -f compose.yaml logs
    docker compose -f compose.yaml down

The container listens on port 8765 internally; Compose publishes it only on 127.0.0.1. For a shared or public deployment, place it behind an authenticated TLS reverse proxy, configure network restrictions, and complete a separate security review first. The built-in server has no user authentication and is not intended to be exposed directly to the public internet. No live deployment is configured or claimed by this repository.

## Repository structure

    .
    ├── .github/workflows/ci.yml
    ├── cpp/
    │   ├── include/stable/engine.hpp
    │   ├── src/engine.cpp
    │   └── tests/test_engine.cpp
    ├── docs/
    │   ├── API.md
    │   ├── DATA_DICTIONARY.md
    │   ├── MODEL.md
    │   ├── OPERATIONS.md
    │   └── SECURITY.md
    ├── stable/
    │   ├── web/{index.html,styles.css,app.js}
    │   ├── cli.py
    │   ├── engine.py
    │   ├── models.py
    │   ├── monte_carlo.py
    │   ├── network_analysis.py
    │   ├── reverse_stress.py
    │   ├── sensitivity.py
    │   ├── scenarios.py
    │   ├── server.py
    │   └── service.py
    ├── tests/
    ├── CMakeLists.txt
    ├── Dockerfile
    ├── CHANGELOG.md
    ├── PLAN.md
    ├── PROGRESS.md
    ├── compose.yaml
    ├── main.cpp
    ├── main.py
    └── pyproject.toml

## Troubleshooting

- **Port already in use:** start with python main.py serve --port 9000 or set STABLE_PORT.
- **Dashboard does not load:** confirm the server process is running and that /api/health returns status ok.
- **Simulation returns an input error:** rates must be in the documented ranges; exposures must be a square numeric matrix with zero diagonal; bank equity and liquid assets cannot exceed total assets.
- **CMake cannot find a compiler:** install a C++17-capable compiler and CMake 3.20+, or run only the Python application and tests.
- **Docker is unavailable:** use the Python quick start; Docker is optional.

## Limitations and responsible use

STABLE is a stylized, closed-system model. It does not include market liquidity depth, endogenous price impact across all asset classes, collateral/netting agreements, resolution regimes, derivatives, central-bank facilities, depositor heterogeneity, sovereign-bank feedback, cross-border legal constraints, supervisory reporting rules, or empirically estimated dependency structures. It assumes constant recoveries and simplified proportional shocks. Synthetic sample institutions must not be confused with real banks. Validate and calibrate the mechanics, parameters, data lineage, and outcomes before using the framework in research, policy, supervision, or business decisions.
