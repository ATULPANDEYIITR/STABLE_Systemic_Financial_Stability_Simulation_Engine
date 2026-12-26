import json
import tempfile
import unittest
from argparse import Namespace
from datetime import datetime
from pathlib import Path

from stable.cli import _backup, _simulate


class CliReportTests(unittest.TestCase):
    def test_database_backup_command_creates_a_consistent_snapshot(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "source.sqlite3"
            backup = Path(temporary_directory) / "backup.sqlite3"
            from stable.storage import RunStore

            store = RunStore(database)
            store.save_run(
                "simulate",
                {"scenario": {"name": "CLI backup"}},
                {"stress_test": {"system_loss_to_assets": 0.1}},
            )
            previous = __import__("os").environ.get("STABLE_DB_PATH")
            __import__("os").environ["STABLE_DB_PATH"] = str(database)
            try:
                self.assertEqual(_backup(Namespace(output=str(backup))), 0)
            finally:
                if previous is None:
                    __import__("os").environ.pop("STABLE_DB_PATH", None)
                else:
                    __import__("os").environ["STABLE_DB_PATH"] = previous
            restored = RunStore(backup)
            self.assertEqual(restored.list_runs()["pagination"]["total"], 1)

    def test_json_export_contains_reproducible_inputs_and_run_metadata(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "stable-report.json"
            exit_code = _simulate(
                Namespace(
                    scenario="adverse",
                    runs=7,
                    seed=123,
                    output=str(output_path),
                )
            )
            self.assertEqual(exit_code, 0)
            report = json.loads(output_path.read_text(encoding="utf-8"))

        self.assertIn("stress_test", report)
        self.assertIn("monte_carlo", report)
        self.assertEqual(report["metadata"]["application"], "STABLE")
        self.assertEqual(report["metadata"]["report_schema_version"], "1.0")
        self.assertEqual(report["metadata"]["engine"], "python")
        generated_at = datetime.fromisoformat(report["metadata"]["generated_at_utc"])
        self.assertIsNotNone(generated_at.tzinfo)
        self.assertEqual(generated_at.utcoffset().total_seconds(), 0)

        self.assertEqual(report["inputs"]["scenario"]["name"], "Adverse")
        self.assertEqual(report["inputs"]["monte_carlo"]["runs"], 7)
        self.assertEqual(report["inputs"]["monte_carlo"]["seed"], 123)
        self.assertEqual(len(report["inputs"]["network"]["banks"]), 5)
        self.assertEqual(len(report["inputs"]["network"]["exposures"]), 5)
        self.assertEqual(report["monte_carlo"]["runs"], 7)
        self.assertEqual(report["monte_carlo"]["seed"], 123)
        self.assertEqual(report["network_analysis"]["network"]["institution_count"], 5)


if __name__ == "__main__":
    unittest.main()
