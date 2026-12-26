# Changelog

All notable changes to this project are documented here.

## [Unreleased]

### Added

- Bounded in-memory per-IP sliding-window rate limiting for authenticated calculation POST endpoints, with configurable request/window settings and HTTP 429 Retry-After responses.
- SQLite-backed persistent storage for simulation, comparison, reverse-stress, and sensitivity runs.
- Paginated/filterable run history, run detail retrieval, and persisted audit events.
- Optional shared Bearer-token protection for simulation and history endpoints, with tab-scoped dashboard token handling.
- Online SQLite backup command and production Compose overlay with Caddy HTTPS termination.
- Persistent Docker data volume, production environment reference, and expanded operations/security/API documentation.

### Changed

- Health checks now report SQLite readiness.
- Successful simulation API responses include a backward-compatible saved-run metadata object.



### Added

- Self-describing CLI JSON reports with versioned metadata, full run inputs, UTC generation time, network diagnostics, and backward-compatible result keys.
- Strict API JSON parsing that rejects duplicate object members, non-standard numeric constants, and excessive nesting.
- Consistent Python and C++ aggregate balance-sheet scale validation to prevent non-finite downstream calculations.

### Fixed

- Convert malformed or excessively nested JSON requests into controlled HTTP 400 responses instead of unhandled request-thread failures.

- Continue recognizing counterparty-asset impairments on previously defaulted lenders in later contagion rounds, while preventing duplicate default events.

### Added

- Institution-level Monte Carlo probability of default and liquidity-shortfall estimates, expected direct/contagion/total loss, and expected remaining equity.
- Institution-level risk metrics in the dashboard table and exported JSON report.
- Reverse stress testing to locate minimum asset shock thresholds for default-count and system-loss targets.
- Two-factor deterministic sensitivity surfaces across asset-price and funding-outflow shocks, including a dashboard heatmap.
- Dashboard controls and results for reverse stress analysis.
- API, model, and validation coverage for attainable and unattainable reverse-stress targets.

## [1.1.0] - 2026-12-24

### Added

- Liquidity-facility coverage and reciprocal bilateral-netting effectiveness in Python and C++17 deterministic engines.
- Institution-level market-loss, fire-sale-loss, liquidity-support, and uncovered-shortfall attribution.
- Weighted PageRank, directed betweenness, lender/borrower degree, exposure concentration HHI, and network density diagnostics.
- Scenario comparison API and dashboard using common random numbers for paired Monte Carlo comparisons.
- Network intelligence and policy-comparison dashboard panels.
- Additional unit, API, HTTP, network, and C++ policy-intervention tests.

### Changed

- Expanded risk result schemas with policy support and netting benefit fields.
- Updated model, API, data dictionary, and operational documentation for advanced features.


## [1.0.0] - 2026-12-24

### Added

- Validated balance-sheet and interbank exposure network models.
- Deterministic asset-shock, funding-outflow, fire-sale, and counterparty-contagion simulation.
- Seeded Monte Carlo stress analysis with distribution, VaR, and CVaR metrics.
- Responsive local dashboard, JSON API, and report export.
- C++17 deterministic reference engine.
- Python unit/integration tests, C++ tests, and GitHub Actions CI.
- Docker and Compose deployment configuration.
- Model methodology, data dictionary, security notes, and operating documentation.

### Changed

- Replaced the starter-only Python and C++ greetings with executable simulation entry points.
- Expanded the README and repository configuration for repeatable setup and verification.

### Notes

- Demonstration institutions and exposures are synthetic. Results are not forecasts or prudential determinations.
