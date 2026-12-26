# STABLE implementation plan

## Definition of done

- [x] Persist completed simulations, scenario comparisons, reverse-stress searches, and sensitivity surfaces in SQLite.
- [x] Add paginated run listing, run-type and scenario-name filtering, and full saved-run retrieval.
- [x] Record run creation, history listing, and saved-run viewing events in an audit table.
- [x] Add optional shared Bearer-token protection for calculation and run-history/audit endpoints.
- [x] Add bounded per-client sliding-window rate limiting for authenticated calculation requests.
- [x] Add online-consistent SQLite backup through the CLI.
- [x] Add persistent container storage and a production HTTPS Compose overlay with Caddy.

- [x] Preserve the original repository state before modification (backup branch created at the original main head).
- [x] Implement validated institution, balance-sheet, scenario, and exposure-network models.
- [x] Implement deterministic direct-loss, liquidity/fire-sale, and counterparty-contagion calculations.
- [x] Implement reproducible Monte Carlo stress distributions with VaR and CVaR statistics.
- [x] Provide a responsive dashboard and local JSON API.
- [x] Add liquidity-facility coverage and reciprocal bilateral netting controls to both deterministic engines.
- [x] Add network diagnostics: PageRank, directed betweenness, degree, density, and concentration HHI.
- [x] Add matched-seed scenario comparison API and dashboard.
- [x] Add reverse stress testing for default-count and system-loss thresholds.
- [x] Add bounded sensitivity surfaces for asset-price and funding-outflow shock combinations with an interactive dashboard heatmap.
- [x] Provide Python and C++17 entry points with automated tests for policy interventions.
- [x] Document reverse-stress monotonicity assumptions, tolerance, and unattainable targets.
- [x] Document model mechanics, limitations, setup, API, configuration, and deployment.
- [x] Add CI configuration for Python linting/testing and C++ build/tests.
- [x] Add container deployment configuration with least-privilege defaults.
- [x] Run the tests/build from a clean local Git clone of the prepared source tree.
- [ ] Verify the production Compose profile against a real domain and host (requires deployment infrastructure and DNS).
- [ ] Perform an end-to-end browser test of token entry and saved-run history (headless browser validation remains an environment limitation).
- [ ] Confirm the latest GitHub Actions workflow result for the complete persistent-deployment branch.
- [ ] Create the requested backup-before-agent tag and a release tag (blocked by the available GitHub write interface; the exact pre-change commit is preserved on a backup branch).
- [ ] Perform a headless visual browser review (local Chromium hangs during startup/shutdown; HTTP integration and JavaScript syntax tests pass).

## Milestones

1. Preservation and baseline — inspect the original state, capture the initial commit, and record existing behavior.
2. Core risk model — validate inputs and implement deterministic direct and network loss propagation.
3. Uncertainty and risk metrics — add seeded Monte Carlo, percentile, VaR, and CVaR outputs.
4. Product interface — deliver a local dashboard, server-side validation, API error handling, and report export.
5. Engineering quality — add Python/C++ tests, CI, security headers, container hardening, and documentation.
6. Advanced systemic analysis — add policy backstops, reciprocal netting, network centrality, matched-seed scenario comparisons, and reverse stress testing.
7. Release verification — verify remote CI, then tag/release where the available GitHub write interface permits.

## Prioritization decisions

- Keep the Python runtime standard-library-only so the core application is easy to install and audit.
- Retain C++17 as a deterministic reference implementation because the repository already contained a C++ entry point.
- Use fictional sample institutions and explicitly illustrative currency units; do not imply calibration to real bank data.
- Bind the local server to loopback by default. Container exposure is loopback-only on the host.
- Do not add paid services, analytics, credentials, external market feeds, or new repository licensing terms.
