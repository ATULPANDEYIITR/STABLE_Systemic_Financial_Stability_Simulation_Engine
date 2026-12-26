# Security notes

## Operating posture

- The Python HTTP server binds to 127.0.0.1 by default.
- The HTTP service has no user authentication, session management, TLS termination, or role-based access control.
- Do not expose the built-in server directly to the public internet.
- For shared deployments, put the service behind an authenticated TLS reverse proxy and apply network access controls, request limits, monitoring, and an independent security review.

## Implemented controls

- Request bodies are limited to 1 MB.
- JSON content type is checked before request parsing.
- JSON parsing rejects duplicate object members, non-standard NaN/Infinity constants, and documents nested deeper than 64 levels with a controlled 400 response.
- Aggregate network assets are bounded to preserve floating-point headroom for the supported stress multipliers and contagion calculations.
- Institution counts, Monte Carlo run counts, rates, balance-sheet values, exposure dimensions, and finite numeric inputs are validated.
- Static routes are allow-listed; request paths are not mapped directly to arbitrary filesystem paths.
- Responses include Content-Security-Policy, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, and Cache-Control: no-store headers.
- Browser rendering uses text nodes for institution labels and error messages rather than inserting user-supplied strings as HTML.
- The server does not log request bodies or user-supplied query strings.
- Container configuration uses a non-root user, read-only root filesystem, dropped capabilities, and no-new-privileges.

## Data handling

The demo data is synthetic. API requests are processed in memory and are not persisted by the application. The downloadable report is generated in the browser from the latest result. Do not submit confidential institution, customer, or supervisory data to a network that has not been approved for that data classification.

## Dependency posture

The Python runtime uses only the standard library. The C++ implementation uses the standard library. CI actions are referenced by major version; production organizations may pin actions to reviewed full commit SHAs under their own supply-chain policy.
