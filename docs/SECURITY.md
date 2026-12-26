# Security notes

## Deployment posture

- The built-in server binds to `127.0.0.1` by default.
- Binding to any non-loopback host requires `STABLE_API_TOKEN` (minimum 32 characters); an unprotected `0.0.0.0`/LAN bind is rejected at startup.
- The HTTP server caps concurrent request workers at 32, uses a 64-connection listener backlog, and applies a 15-second socket timeout.
- Simulation, comparison, reverse-stress, and sensitivity POST requests are limited by a bounded in-memory sliding window after any configured authentication check: 30 requests per connecting IP per 60 seconds by default. Exceeding the limit returns HTTP 429 and a Retry-After header.
- Rate-limit state is process-local and resets on restart. When all callers connect through one reverse proxy, they share the proxy's source-IP bucket; the server deliberately does not trust arbitrary X-Forwarded-For headers.
- The production Compose overlay places Caddy in front of STABLE for HTTPS termination and keeps the application port on host loopback.
- When `STABLE_API_TOKEN` is configured, it must contain at least 32 characters and is checked using a constant-time comparison.
- Simulation POST endpoints and run-history/audit GET endpoints require a Bearer token when token authentication is enabled.
- The dashboard keeps the token in tab-scoped `sessionStorage`, sends it only in the Authorization header, and does not write it into reports or URLs.
- This is a single shared-token access mode. It does not provide named users, RBAC, SSO, session revocation, or per-user attribution.

Do not expose the built-in HTTP server directly to the public internet. Use the production HTTPS profile or an equivalent authenticated TLS reverse proxy and apply host/network controls.

## Implemented controls

- Calculation POSTs are rate-limited per connecting IP after any configured authentication check; the limiter stores bounded in-memory state and rejects excess requests before reading or calculating the request body.
- Request bodies are limited to 1 MB.
- JSON parsing rejects duplicate object members, non-standard NaN/Infinity constants, and documents nested deeper than 64 levels.
- Aggregate network assets are bounded to preserve floating-point headroom.
- Institution counts, Monte Carlo run counts, rates, balance-sheet values, exposure dimensions, and finite numeric inputs are validated.
- Run-history queries use parameterized SQL, bounded pagination, allow-listed run types, and bounded search strings.
- SQLite uses foreign keys, WAL journaling, a five-second busy timeout, and full synchronous commits.
- Newly created SQLite database files are restricted to owner read/write permissions on POSIX systems where chmod is available.
- Static routes are allow-listed; request paths are not mapped directly to arbitrary filesystem paths.
- Responses include Content-Security-Policy, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, and Cache-Control: no-store headers.
- Browser rendering uses text nodes for saved-run data and error messages rather than inserting user-supplied strings as HTML.
- The server does not log request bodies, authorization headers, or query strings.
- The STABLE container runs as a non-root user with a read-only root filesystem, a dedicated writable data volume, dropped capabilities, and no-new-privileges.
- Caddy terminates HTTPS in the optional production Compose profile.

## Data handling

The synthetic demo network is fictional. Submitted network inputs, scenario assumptions, model outputs, run-history records, and audit events are stored in the configured SQLite database. Protect the database volume and exported backups according to the sensitivity of the submitted data.

The application does not encrypt the SQLite database at rest. Use encrypted host/volume storage and protected backups when the data classification requires it. Do not submit confidential institution, customer, or supervisory data to an environment that has not been approved for the data.

## Remaining security work

The shared-token design is appropriate only for a controlled single-operator deployment. A multi-user institution deployment should use a properly managed identity provider, per-user authorization, role enforcement, per-user quotas, secret rotation, independent security testing, and a formal operational threat model. Process-local IP rate limiting is implemented for calculation endpoints, but it is not a distributed or identity-aware quota system.

## Dependency posture

The Python runtime and C++ engine use their standard libraries. Caddy is an optional external container dependency in the production overlay. CI actions are referenced by major version; production organizations may pin actions to reviewed full commit SHAs under their supply-chain policy.
