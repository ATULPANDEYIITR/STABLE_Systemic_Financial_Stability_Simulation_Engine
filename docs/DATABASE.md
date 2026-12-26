# STABLE database schema

## Storage engine

STABLE uses Python's built-in `sqlite3` module. No third-party database driver or ORM is required.

Default database path:

```text
data/stable.sqlite3
```

Override it with `STABLE_DB_PATH`. Docker deployments use `/app/data/stable.sqlite3` on the persistent `stable_data` named volume.

Schema version is stored in SQLite's `PRAGMA user_version`. The current schema version is **1**. Schema setup is idempotent. Future incompatible schema changes must introduce an explicit migration and advance `user_version`; the application refuses to open a database whose schema version is newer than it supports.

## Tables

### simulation_runs

One row represents one successful completed calculation.

| Column | Type | Meaning |
|---|---|---|
| `id` | TEXT PRIMARY KEY | 32-character lowercase UUID hex identifier |
| `created_at` | TEXT | UTC ISO-8601 timestamp |
| `run_type` | TEXT | `simulate`, `compare`, `reverse-stress`, or `sensitivity` |
| `scenario_name` | TEXT | Scenario or comparison reference name |
| `system_loss_to_assets` | REAL nullable | Main deterministic loss ratio or selected worst-case ratio |
| `defaulted_institutions` | INTEGER nullable | Corresponding deterministic default count |
| `payload_json` | TEXT | Complete original JSON request |
| `result_json` | TEXT | Complete calculation result before the response-only `run` metadata is attached |

Indexes:

- `idx_runs_created`: newest-first history retrieval.
- `idx_runs_type_created`: filtered history by run type and creation time.
- `idx_runs_scenario`: scenario-name filtering.

### audit_events

Append-only through the application API. One row represents a recorded application activity.

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT | Monotonic event identifier |
| `created_at` | TEXT | UTC ISO-8601 timestamp |
| `event_type` | TEXT | Current values include `simulation.created`, `simulation.history.listed`, and `simulation.viewed` |
| `run_id` | TEXT nullable | Related saved run ID |
| `details_json` | TEXT | Small JSON metadata object; never contains bearer tokens |

A foreign key links a non-null `run_id` to `simulation_runs.id`. Index `idx_audit_created` supports newest-first event retrieval.

The audit table is an application audit trail, not a tamper-proof ledger. Anyone with direct write access to the database file can modify it.

## Transaction and concurrency behavior

- Each store operation opens and closes its own connection, which is suitable for the threaded HTTP server.
- SQLite foreign-key enforcement is enabled on each connection.
- WAL journaling is enabled for reader/writer coexistence.
- A five-second busy timeout bounds lock waiting.
- Full synchronous commits are requested for database connections.
- A run row and its `simulation.created` audit event are committed in one transaction.
- A computation is not returned as successful if its result cannot be saved.

The application is designed for one running STABLE instance using one local SQLite file. Do not mount one SQLite database file concurrently into multiple application replicas or hosts.

## Data lifecycle and retention

Run records are retained until an operator archives or removes the database through a controlled maintenance procedure. There is currently no automatic retention or deletion policy. Database size therefore grows with saved runs, especially large scenario comparisons. Monitor the volume and maintain backups.

Saved payloads include user-submitted institution names, balance sheets, exposures, scenario parameters, and results. Treat the database and backups according to the highest sensitivity of the inputs. SQLite encryption at rest is not included; use encrypted host or volume storage where required.

## Backup

Use the online SQLite backup API while the service is running:

```powershell
python main.py backup --output backups/stable-backup.sqlite3
```

The command refuses to overwrite an existing backup file. For restore instructions and Docker volume handling, see [OPERATIONS.md](OPERATIONS.md).
