# Operations and deployment

## Local operation

Run python main.py from the repository root. The dashboard and API are served on 127.0.0.1:8765. Use /api/health as a readiness check. Stop the process with Ctrl+C.

## Environment

- STABLE_HOST: bind address. Defaults to 127.0.0.1.
- STABLE_PORT: TCP port. Defaults to 8765.

.env.example is a reference for these variables. The application does not load .env files automatically.

## Container operation

Run docker compose -f compose.yaml up --build -d. Compose maps the service to host loopback only. The container runs as UID 10001, with a read-only filesystem, a temporary /tmp, no Linux capabilities, and no-new-privileges. The health check calls /api/health.

For a shared environment, keep the application behind a TLS reverse proxy and add authentication and network controls outside this project. Never widen the port binding without an explicit security design review.

## Routine checks

    python -m unittest discover -s tests -v
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    cmake --build build --parallel
    ctest --test-dir build --output-on-failure
    curl --fail http://127.0.0.1:8765/api/health

## Backup and reports

The service does not maintain a database or save submitted simulation inputs. Export a JSON report from the dashboard when a run needs to be retained. Protect exported reports according to the sensitivity of their underlying inputs.

## Recovery

The application is stateless. Re-deploy from a reviewed source revision and re-run the test suite. Preserve and version any separately managed input datasets; they are not part of the synthetic demo repository.
