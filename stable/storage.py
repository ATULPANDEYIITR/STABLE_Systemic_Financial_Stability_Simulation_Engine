"""Durable SQLite storage for simulation runs and audit events."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
RUN_TYPES = {"simulate", "compare", "reverse-stress", "sensitivity"}


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _json_dump(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), allow_nan=False)


class _ClosingConnection(sqlite3.Connection):
    """SQLite connection that closes after its transaction context exits."""

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


class RunStore:
    """Small transactional run history backed by SQLite's durable file storage.

    Each operation opens its own connection so the store is safe to share between
    the HTTP server's request threads. SQLite WAL and a bounded busy timeout
    coordinate concurrent readers and writers.
    """

    def __init__(self, database_path: str | Path) -> None:
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.path, timeout=5.0, factory=_ClosingConnection
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA synchronous = FULL")
        return connection

    def _connection(self) -> sqlite3.Connection:
        return self._connect()

    def _initialize(self) -> None:
        new_database = not self.path.exists()
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = FULL")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"database schema version {version} is newer than supported "
                    f"version {SCHEMA_VERSION}"
                )
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS simulation_runs (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    run_type TEXT NOT NULL,
                    scenario_name TEXT NOT NULL,
                    system_loss_to_assets REAL,
                    defaulted_institutions INTEGER,
                    payload_json TEXT NOT NULL,
                    result_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_runs_created
                    ON simulation_runs(created_at DESC, id DESC);
                CREATE INDEX IF NOT EXISTS idx_runs_type_created
                    ON simulation_runs(run_type, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_runs_scenario
                    ON simulation_runs(scenario_name);
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    run_id TEXT,
                    details_json TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES simulation_runs(id)
                );
                CREATE INDEX IF NOT EXISTS idx_audit_created
                    ON audit_events(created_at DESC, id DESC);
                """
            )
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        if new_database and os.name != "nt":
            try:
                self.path.chmod(0o600)
            except OSError:
                pass

    @staticmethod
    def _scenario_name(run_type: str, payload: dict) -> str:
        if run_type == "compare":
            scenarios = payload.get("scenarios") or []
            name = scenarios[0].get("name", "Scenario comparison") if scenarios else "Scenario comparison"
        else:
            scenario = payload.get("scenario") or {}
            name = scenario.get("name", run_type)
        return str(name)[:80]

    @staticmethod
    def _metrics(run_type: str, result: dict) -> tuple[float | None, int | None]:
        stress = result.get("stress_test")
        if run_type == "compare":
            results = result.get("results") or []
            stress = results[0].get("stress_test") if results else None
        elif run_type == "reverse-stress":
            reverse = result.get("reverse_stress") or {}
            stress = reverse.get("at_threshold") or reverse.get("below_threshold")
        elif run_type == "sensitivity":
            summary = result.get("summary") or {}
            worst_case = summary.get("worst_case") or {}
            return (
                worst_case.get("system_loss_to_assets"),
                worst_case.get("defaulted_institutions"),
            )
        if not isinstance(stress, dict):
            return None, None
        return stress.get("system_loss_to_assets"), stress.get("defaulted_institutions")

    @staticmethod
    def _summary(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "run_type": row["run_type"],
            "scenario_name": row["scenario_name"],
            "system_loss_to_assets": row["system_loss_to_assets"],
            "defaulted_institutions": row["defaulted_institutions"],
        }

    def save_run(self, run_type: str, payload: dict, result: dict) -> dict:
        if run_type not in RUN_TYPES:
            raise ValueError("unsupported simulation run type")
        run_id = uuid.uuid4().hex
        created_at = _utc_now()
        loss_ratio, default_count = self._metrics(run_type, result)
        summary = {
            "id": run_id,
            "created_at": created_at,
            "run_type": run_type,
            "scenario_name": self._scenario_name(run_type, payload),
            "system_loss_to_assets": loss_ratio,
            "defaulted_institutions": default_count,
        }
        payload_json = _json_dump(payload)
        result_json = _json_dump(result)
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO simulation_runs (
                    id, created_at, run_type, scenario_name,
                    system_loss_to_assets, defaulted_institutions,
                    payload_json, result_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    created_at,
                    run_type,
                    summary["scenario_name"],
                    loss_ratio,
                    default_count,
                    payload_json,
                    result_json,
                ),
            )
            connection.execute(
                """
                INSERT INTO audit_events (created_at, event_type, run_id, details_json)
                VALUES (?, ?, ?, ?)
                """,
                (
                    created_at,
                    "simulation.created",
                    run_id,
                    _json_dump({"run_type": run_type, "scenario_name": summary["scenario_name"]}),
                ),
            )
        return summary

    def list_runs(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        run_type: str | None = None,
        query: str | None = None,
    ) -> dict:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 100_000:
            raise ValueError("offset must be an integer between 0 and 100000")
        if run_type is not None and run_type not in RUN_TYPES:
            raise ValueError("run_type is not supported")
        if query is not None and (not isinstance(query, str) or len(query) > 80):
            raise ValueError("query must contain at most 80 characters")

        clauses = []
        parameters: list[object] = []
        if run_type:
            clauses.append("run_type = ?")
            parameters.append(run_type)
        if query:
            clauses.append("instr(lower(scenario_name), lower(?)) > 0")
            parameters.append(query)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._connection() as connection:
            total = connection.execute(
                "SELECT COUNT(*) FROM simulation_runs" + where, parameters
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT * FROM simulation_runs"
                + where
                + " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                [*parameters, limit, offset],
            ).fetchall()
        return {
            "items": [self._summary(row) for row in rows],
            "pagination": {"limit": limit, "offset": offset, "total": total},
        }

    def get_run(self, run_id: str) -> dict | None:
        if len(run_id) != 32 or any(character not in "0123456789abcdef" for character in run_id):
            return None
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM simulation_runs WHERE id = ?", (run_id,)
            ).fetchone()
        if row is None:
            return None
        return {
            **self._summary(row),
            "inputs": json.loads(row["payload_json"]),
            "result": json.loads(row["result_json"]),
        }

    def record_event(
        self,
        event_type: str,
        *,
        run_id: str | None = None,
        details: dict | None = None,
    ) -> None:
        if not event_type or len(event_type) > 80:
            raise ValueError("event_type must contain between 1 and 80 characters")
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO audit_events (created_at, event_type, run_id, details_json)
                VALUES (?, ?, ?, ?)
                """,
                (_utc_now(), event_type, run_id, _json_dump(details or {})),
            )

    def list_audit(self, *, limit: int = 50, offset: int = 0) -> dict:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 100_000:
            raise ValueError("offset must be an integer between 0 and 100000")
        with self._connection() as connection:
            total = connection.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0]
            rows = connection.execute(
                """
                SELECT id, created_at, event_type, run_id, details_json
                FROM audit_events ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
        return {
            "items": [
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "event_type": row["event_type"],
                    "run_id": row["run_id"],
                    "details": json.loads(row["details_json"]),
                }
                for row in rows
            ],
            "pagination": {"limit": limit, "offset": offset, "total": total},
        }

    def ping(self) -> bool:
        with self._connection() as connection:
            return connection.execute("SELECT 1").fetchone()[0] == 1

    def backup(self, destination: str | Path) -> Path:
        target = Path(destination).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.resolve() == self.path.resolve():
            raise ValueError("backup destination must differ from the live database")
        if target.exists():
            raise FileExistsError(f"backup destination already exists: {target}")
        with self._connection() as source, sqlite3.connect(
            target, factory=_ClosingConnection
        ) as output:
            source.backup(output)
        if os.name != "nt":
            try:
                target.chmod(0o600)
            except OSError:
                pass
        return target
