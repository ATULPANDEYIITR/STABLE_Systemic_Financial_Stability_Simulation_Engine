# STABLE development progress

## Current delivery

The original application now includes the systemic-risk engine, dashboard, JSON API, Monte Carlo analysis, network diagnostics, scenario comparison, reverse stress testing, sensitivity surfaces, C++17 reference implementation, and automated Python/C++ CI.

The current development branch extends the application with durable run history, audit events, optional shared-token protection, bounded per-IP rate limiting for calculation requests, online database backups, and a persistent HTTPS container deployment profile.

## Current branch and pull request

- Branch: `agent/harden-json-and-reproducible-reports`
- Pull request: [#1](https://github.com/ATULPANDEYIITR/STABLE_Systemic_Financial_Stability_Simulation_Engine/pull/1)
- Base branch: `main`
- Previous verified application baseline: commit `59348df121a6cdbb8f899940e491ffe77bb99c94`
- Development is kept on the PR branch. The default branch is not changed by this work.

## Persistent application capabilities added

- SQLite database with schema version 1 and WAL journaling.
- Transactional persistence of simulation, scenario comparison, reverse-stress, and sensitivity runs.
- Original request inputs and complete result snapshots for each saved run.
- Paginated run history, filtering by run type, scenario-name substring search, and record detail retrieval.
- Audit events for run creation, history listing, and run viewing.
- Optional shared Bearer-token protection for calculation, run-history, and audit endpoints.
- Bounded in-memory sliding-window rate limit for calculation POSTs after any configured token check, defaulting to 30 requests per connecting IP per 60 seconds; excess requests receive HTTP 429 and Retry-After.
- Browser token prompt using tab-scoped session storage.
- SQLite online backup command: `python main.py backup --output <new-file>`.
- Persistent Docker data volume and a Caddy HTTPS production overlay.
- Health endpoint reports SQLite readiness.
- Database schema and production operating documentation.

## Validation history and current status

The previous application reliability slice was verified by GitHub Actions run `51909034436`:
- Python 3.11, 3.12, and 3.13 passed Ruff, JavaScript syntax, compilation, 54 unit/integration tests each, CLI smoke test, and JSON report validation.
- C++17 Release build, CTest 1/1, and reference executable passed.

The persistent/deployment feature set introduced new tests and a production Compose configuration. Its first CI attempts exposed import-order issues before the Python test step could start. Those findings were corrected. Subsequent test evidence must be taken from the newest run on the final branch head; older failed/cancelled runs are not evidence of the current revision.

## Deployment boundary

The production Compose profile is prepared but not deployed to a public host. A real domain, DNS records, Docker host, and unique `STABLE_API_TOKEN` must be supplied by the operator. The included token is a single shared access secret; multi-user identity, RBAC, SSO, distributed or identity-aware rate quotas, horizontal scaling, market-data integration, and formal regulatory certification are not implemented. The in-memory IP limiter resets on restart; behind one reverse proxy, all proxied requests share that proxy's bucket.

SQLite is intended for one application instance with a persistent local volume. Do not mount the same database file into multiple application replicas. The SQLite database is not encrypted at rest; use encrypted host storage and protected backups when required.

## Next operational checks

1. Verify the latest full CI matrix on the final PR head.
2. Execute the base and production Docker Compose profiles on an operator-controlled host.
3. Configure DNS and verify Caddy certificate issuance and HTTPS routing.
4. Perform a browser end-to-end check for token entry, simulation submission, saved-run history, and retrieval.
5. Test backup and restore on the actual persistent data volume.
6. Before institutional multi-user use, integrate a managed identity provider and role-based authorization.
7. Validate the rate limit under the actual reverse-proxy topology; decide whether a distributed store and per-user quotas are required.
