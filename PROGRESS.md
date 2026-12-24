# STABLE agent progress

## Current status

**The advanced systemic-risk application is implemented on the remote main branch. The full Python/C++ CI matrix passed on commit `8f21cbdd`; institution-level Monte Carlo metrics are included in the current feature changeset.** The original source snapshot is preserved on branch `backup-before-agent` at initial commit `4f9c8b1e85050956482e5822314c4b13bce46d75`. Latest pushed application commit before the advanced stage was `20be96b565c1c6a5738bae2646d66d05dda681d2`. Advanced feature commits: `427d650` (policy interventions and network diagnostics), `18b7989` (dashboard and scenario comparison), and `a314632` (C++ parity and methodology documentation). Reverse stress testing and the advanced dashboard are pushed in commit `b2650fe4cca5a752b66b7d049ff1e7ef45810321`.

## Completed

- Confirmed GitHub repository access: owner-level permissions include admin, maintain, pull, and push.
- Inspected the original default branch (`main`), tracked files, recent history, issues, pull requests, branches, and Actions state.
- Baseline: five-file starter repository; no application logic, tests, or CI workflow; no issues or pull requests.
- Preserved the original branch head on `backup-before-agent`; no existing files or branches were deleted.
- Implemented validated Python domain models and deterministic balance-sheet/liquidity/fire-sale/network-contagion simulation.
- Implemented seeded Monte Carlo stress analysis, 95% VaR/CVaR, 99th percentile, and loss-distribution histogram.
- Implemented a local HTTP API and responsive dashboard with scenario controls, loss attribution, histogram, directional exposure map, institution table, and JSON report export.
- Made the loss-composition visualization use SVG geometry attributes instead of JavaScript inline styles, compatible with the strict Content Security Policy.
- Implemented a C++17 deterministic reference engine and CTest coverage.
- Added liquidity-facility coverage and bilateral netting effectiveness to both Python and C++ deterministic engines.
- Added weighted PageRank, directed betweenness, in/out degree, borrower HHI, and network density diagnostics.
- Added scenario comparison across baseline, adverse, severe, current assumptions, and policy-supported adverse cases using matched random seeds.
- Added network-intelligence and scenario-comparison dashboard panels and exposed `POST /api/compare`.
- Added a bounded reverse-stress search to find the minimum asset shock for either a target default count or system-loss ratio.
- Added a two-factor sensitivity engine and dashboard heatmap for asset-price shock and funding-outflow combinations, with per-cell systemic outcomes and grid validation.
- Corrected contagion loss accounting so already-defaulted lenders still recognize later losses on their remaining counterparty claims without entering the default cascade twice; added matched Python/C++ regression tests.
- Added institution-level Monte Carlo probability of default and liquidity shortfall, expected direct/contagion/total loss, and expected remaining equity; exposed metrics in the dashboard table and JSON report.
- Added deterministic reverse stress bisection for default-count and system-loss thresholds, including explicit unattainable outcomes; exposed `POST /api/reverse-stress` and dashboard controls.
- Added 51 Python unit/integration tests, GitHub Actions CI, container configuration, `.env.example`, `.gitignore`, `PLAN.md`, `CHANGELOG.md`, and model/API/security/operations documentation.
- Previous pre-advanced local verification: 22/22 Python tests passed; C++17 Release build succeeded; CTest 1/1 passed; C++ reference executable ran; Node JavaScript syntax check passed; CLI emitted valid JSON for seeded scenarios.
- Clean local clone of the prepared source snapshot was also tested earlier: Python suite, CLI smoke, C++ build, and CTest passed.
- Common credential/private-key pattern scan found no matches. No secrets were committed.
- Pushed all source changes using GitHub Git-data operations and non-forced, expected-head fast-forward ref updates.

## Remote CI status

- CI run `51501482100` for the pre-advanced `20be96b` commit completed successfully.
- CI run `51502498877` for advanced core commit `427d650` passed its C++17 job; the Python matrix was still queued/in progress at last check.
- CI run `51502649908` was created for dashboard commit `18b7989`; it was superseded by the C++ parity commit before a full result was available.
- CI run `51502877159` for C++ parity commit `a314632` was superseded before full completion.
- CI run `51500476211` on `4eca1dd` failed at Ruff due import ordering, typing/import modernization, and style findings. Its failure is retained in GitHub Actions history.
- CI run `51500841637` was superseded/cancelled after a Ruff remediation push; its Python lint job exposed optional TRY style rules.
- CI run `51501061757` was superseded/cancelled after a further lint-scope adjustment.
- Latest full run `51501207693` on `fc0c491`: C++17 configure/build/CTest/reference job passed; Python 3.12 stopped at one Ruff I001 warning on the small root launcher. Python 3.11/3.13 had been queued or in progress. A narrow per-file exception for that one bootstrap import-order rule is being committed; the main package and tests retain Ruff checks.
- The pre-advanced main commit had a fully green CI run. The advanced-feature commits require their own successful Python and C++ matrix confirmation.
- CI run `51503211169` for `b2650fe` failed on a stale C++ aggregate initializer and an import-order issue in `tests/test_service.py`. The job logs identified both causes. The C++ engine and tests are being corrected, and the reverse-stress service fixture is being replaced with a valid isolated two-bank network.
- CI run `51505166175` on `8f21cbdd` completed successfully: Python 3.11, 3.12, and 3.13 each passed Ruff, JavaScript syntax, compilation, tests, CLI smoke, and JSON validation; C++17 Release build, CTest, and reference executable also passed.
- The institution-level Monte Carlo extension adds institution-level PD/liquidity frequency and expected-loss attribution.

## Latest verified CI

- GitHub Actions run `51505680593` on commit `96382786a97cf6e67e248d321e9592acbf42095f` completed with conclusion `success`.
- Python 3.11, 3.12, and 3.13 each passed Ruff, JavaScript syntax, Python compilation, all 51 unit/integration tests, CLI smoke, and JSON report validation.
- C++17 Release configure/build, CTest, and the C++ reference executable passed.
- The run's 51-test output explicitly reports `Ran 51 tests` and `OK`.

## Validation limits

- Direct local `git clone` from GitHub was blocked because this execution environment could not resolve `github.com`. GitHub Actions itself successfully checked out the repository; source updates were made with the authenticated GitHub Git-data API. A clean local clone of the prepared source snapshot was tested, but it was not a fresh clone from GitHub.
- Headless Chromium does not complete startup/shutdown in this environment (DBus/zygote errors and timeout). This is not counted as a visual browser pass. Dashboard route/API tests and JavaScript syntax checks pass.
- Ruff is not installed in the local execution environment; CI installs and runs it remotely.
- Docker is not installed locally; the Dockerfile/Compose configuration is reviewed but not built or run.
- No live hosting credentials or pre-existing deployment target were available; deployment configuration is prepared, not deployed.
- The GitHub connector exposed branch creation/ref update but no tag-object/ref or release creation action. The initial commit is protected on the backup branch, but the requested backup and release tags have not been created.

## Decisions and constraints

- Keep runtime dependencies to Python's standard library.
- Keep demo institutions/exposures fictional and amounts in illustrative, consistent units.
- Use non-forced fast-forward Git ref updates only; no history rewriting.
- Do not claim visual browser testing, container execution, public deployment, tag creation, or a green CI result unless confirmed.
- No real-world institution data, model calibration, guarantees, market-data connectivity, or authentication is claimed.

## Next steps

1. Preserve the green CI state while extending model scope.
2. Any future macro-financial feedback or calibration work must introduce explicit equations, data provenance, sensitivity controls, and independent validation rather than silently changing the current baseline mechanics.
