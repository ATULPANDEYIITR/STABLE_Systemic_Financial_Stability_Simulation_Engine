# Operations and deployment

## Runtime configuration

The application uses the Python standard library and SQLite. It does not load `.env` files itself; Docker Compose reads `.env` automatically.

| Variable | Default | Purpose |
|---|---|---|
| `STABLE_HOST` | `127.0.0.1` | HTTP bind address |
| `STABLE_PORT` | `8765` | HTTP port |
| `STABLE_DB_PATH` | `data/stable.sqlite3` | SQLite database path |
| `STABLE_API_TOKEN` | empty | Optional on loopback; required for non-loopback binds; minimum 32 characters |
| `STABLE_RATE_LIMIT_REQUESTS` | `30` | Maximum calculation POSTs per connecting IP during the window; `0` disables; valid range 0–1000 |
| `STABLE_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding-window duration in seconds; valid range 1–86400 |

An empty API token keeps loopback-only development convenient. Binding to a non-loopback host requires a unique token of at least 32 characters and the service should remain behind HTTPS. This is a single shared-token access mode, not multi-user identity or role-based access control. The server caps concurrent workers at 32 and applies a 15-second socket timeout. Calculation POSTs are limited to 30 per connecting IP per 60-second sliding window by default, after any configured token check; a rejected call returns HTTP 429 with `Retry-After`. The limit and window are configurable with the variables above. Setting the request limit to 0 disables it and is not recommended for network-facing environments.

Generate a token:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Local development

```powershell
python main.py serve
```

Open `http://127.0.0.1:8765`. The first successful run creates `data/stable.sqlite3`. The dashboard asks for the API token when `STABLE_API_TOKEN` is configured and keeps it in the current browser tab's session storage.

To configure a token in PowerShell before starting the app:

```powershell
$env:STABLE_API_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(48))"
python main.py serve
```

For local durable data at a custom path:

```powershell
$env:STABLE_DB_PATH = "C:\\STABLE\\data\\stable.sqlite3"
python main.py serve
```

## Local container deployment

Copy `.env.example` to `.env`, replace `STABLE_API_TOKEN` with a generated unique token, then run:

```powershell
Copy-Item .env.example .env
docker compose -f compose.yaml up --build -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml logs -f stable
```

The app is published only on host loopback at `127.0.0.1:8765`. Its database lives in the named `stable_data` volume. The application container runs as UID 10001 with a read-only root filesystem, a writable data volume, dropped Linux capabilities, and no-new-privileges.

## Production HTTPS deployment

Requirements:

- A Linux host with Docker Engine and the Compose plugin.
- A DNS A/AAAA record for `STABLE_DOMAIN` pointing to the host.
- Inbound TCP ports 80 and 443 reachable for Caddy's automatic certificate issuance and HTTPS.
- A unique `STABLE_API_TOKEN` with at least 32 characters.

Set `STABLE_DOMAIN` and `STABLE_API_TOKEN` in `.env`, then deploy:

```bash
docker compose -f compose.yaml -f compose.production.yaml config
docker compose -f compose.yaml -f compose.production.yaml up --build -d
docker compose -f compose.yaml -f compose.production.yaml ps
docker compose -f compose.yaml -f compose.production.yaml logs -f
```

Caddy terminates TLS and proxies to the app on the private Compose network. STABLE's own port remains bound to host loopback. Caddy's certificate and configuration state are retained in named volumes. Do not publish the STABLE port on a public interface or disable the bearer-token requirement.

## API readiness and authentication

- `GET /api/health` is an unauthenticated readiness probe and reports whether SQLite is available.
- `GET /api/auth/status` reports whether a token is configured; it never reveals the token.
- Simulation POST endpoints require `Authorization: Bearer <token>` when configured.
- `GET /api/runs`, `GET /api/runs/{id}`, and `GET /api/audit` require the token when configured.
- Static dashboard assets and synthetic `GET /api/demo` data remain public.

The browser prompts for the token and holds it in tab-scoped session storage. Do not paste the token into URLs, query parameters, reports, or source control.

## Run history and API reference

Completed simulation, comparison, reverse-stress, and sensitivity requests are stored with their original input payload and full result. The history API supports bounded pagination, run-type filtering, and scenario-name search. The audit table records run creation, history listing, and run viewing events.

See [API.md](API.md) for endpoint and response contracts and [DATABASE.md](DATABASE.md) for the SQLite schema and storage lifecycle.

## Backup and recovery

Create an online-consistent SQLite backup while the application is running:

```powershell
python main.py backup --output backups/stable-backup.sqlite3
```

The backup command uses SQLite's online backup API, so it safely includes committed WAL data. It refuses to overwrite an existing destination. Protect backups because they contain submitted input networks and simulation results.

For Docker, use the same application command inside the container:

```powershell
docker compose exec stable python main.py backup --output /tmp/stable-backup.sqlite3
docker compose cp stable:/tmp/stable-backup.sqlite3 .\\backups\\stable-backup.sqlite3
```

Restore procedure:

1. Stop STABLE: `docker compose down`.
2. Preserve a copy of the current database volume before replacing it.
3. Restore the verified backup as `stable.sqlite3` in the mounted data directory with ownership UID/GID 10001.
4. Start STABLE and verify `/api/health`, run history, and a small synthetic simulation.

For a named-volume restore, use a controlled one-off container or an operator-approved volume maintenance procedure. Do not copy only the main SQLite file while the service is live; use the online backup command.

## Routine verification

```powershell
python -m unittest discover -s tests -v
node --check stable/web/app.js
python main.py simulate --scenario adverse --runs 25 --seed 7 --output stable-smoke.json
python -c "import json; json.load(open('stable-smoke.json', encoding='utf-8'))"
```

For the C++17 reference engine:

```powershell
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

## Operational boundaries

The included deployment profile is suitable for a single trusted operator or a small controlled installation. It does not include multi-user accounts, RBAC, SSO, distributed or identity-aware rate quotas, horizontal scaling, distributed job queues, external market-data connections, or regulatory certification. The in-memory IP limiter resets on process restart. When deployed behind one reverse proxy, all requests reaching the application from that proxy share one source-IP bucket because forwarded client headers are not trusted. SQLite is intended for a single application instance with a persistent local volume; do not mount the same database file into multiple app replicas.
