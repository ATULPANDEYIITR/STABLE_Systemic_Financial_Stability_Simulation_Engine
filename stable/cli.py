"""Command-line entry points for the STABLE simulator."""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from . import __version__
from .engine import run_stress_test
from .models import MonteCarloConfig
from .monte_carlo import run_monte_carlo
from .network_analysis import analyze_network
from .scenarios import demo_network, scenario_presets
from .server import serve
from .storage import RunStore


def _simulate(args: argparse.Namespace) -> int:
    network = demo_network()
    scenario = scenario_presets()[args.scenario]
    config = MonteCarloConfig(runs=args.runs, seed=args.seed)
    stress = run_stress_test(network, scenario).to_dict()
    monte_carlo = run_monte_carlo(network, scenario, config)
    report = {
        "metadata": {
            "application": "STABLE",
            "version": __version__,
            "report_schema_version": "1.0",
            "engine": "python",
            "scenario_preset": args.scenario,
            "generated_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        },
        "inputs": {
            "network": {
                "banks": [asdict(bank) for bank in network.banks],
                "exposures": [list(row) for row in network.exposures],
            },
            "scenario": asdict(scenario),
            "monte_carlo": asdict(config),
        },
        "stress_test": stress,
        "monte_carlo": monte_carlo,
        "network_analysis": analyze_network(network),
    }
    rendered = json.dumps(report, indent=2, allow_nan=False)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        print(f"Report written to {args.output}")
    else:
        print(rendered)
    return 0


def _backup(args: argparse.Namespace) -> int:
    database_path = Path(os.getenv("STABLE_DB_PATH", "data/stable.sqlite3"))
    if not database_path.is_file():
        raise FileNotFoundError(f"STABLE database does not exist: {database_path}")
    destination = RunStore(database_path).backup(args.output)
    print(f"Database backup written to {destination}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stable",
        description="Systemic financial stability stress testing and contagion simulation.",
    )
    subparsers = parser.add_subparsers(dest="command")
    serve_parser = subparsers.add_parser("serve", help="start the local interactive dashboard")
    serve_parser.add_argument("--host", default=os.getenv("STABLE_HOST", "127.0.0.1"))
    serve_parser.add_argument("--port", type=int, default=int(os.getenv("STABLE_PORT", "8765")))
    serve_parser.set_defaults(handler=lambda args: (serve(args.host, args.port) or 0))

    simulate_parser = subparsers.add_parser("simulate", help="run a reproducible demo stress test")
    simulate_parser.add_argument("--scenario", choices=sorted(scenario_presets()), default="adverse")
    simulate_parser.add_argument("--runs", type=int, default=500)
    simulate_parser.add_argument("--seed", type=int, default=42)
    simulate_parser.add_argument("--output", help="optional JSON report path")
    simulate_parser.set_defaults(handler=_simulate)

    backup_parser = subparsers.add_parser("backup", help="create a consistent SQLite database backup")
    backup_parser.add_argument("--output", required=True, help="new destination path for the backup")
    backup_parser.set_defaults(handler=_backup)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        args = parser.parse_args(["serve"])
    try:
        return args.handler(args)
    except (OSError, ValueError) as error:
        parser.exit(2, f"stable: error: {error}\n")
    return 2
