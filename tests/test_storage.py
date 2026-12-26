import json
import tempfile
import unittest
from pathlib import Path

from stable.storage import RunStore


class RunStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "stable.sqlite3"
        self.store = RunStore(self.database_path)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_save_list_and_get_run_preserves_inputs_and_results(self):
        payload = {
            "network": {"banks": [{"id": "a"}, {"id": "b"}]},
            "scenario": {"name": "Adverse"},
            "monte_carlo": {"runs": 25, "seed": 17},
        }
        result = {
            "stress_test": {
                "system_loss_to_assets": 0.125,
                "defaulted_institutions": 1,
            }
        }
        saved = self.store.save_run("simulate", payload, result)
        self.assertEqual(saved["scenario_name"], "Adverse")
        listing = self.store.list_runs(limit=10)
        self.assertEqual(listing["pagination"]["total"], 1)
        self.assertEqual(listing["items"][0]["id"], saved["id"])
        record = self.store.get_run(saved["id"])
        self.assertEqual(record["inputs"], payload)
        self.assertEqual(record["result"], result)

    def test_filters_runs_and_paginates(self):
        for name in ("Baseline", "Adverse", "Severe"):
            self.store.save_run(
                "simulate",
                {"scenario": {"name": name}},
                {"stress_test": {"system_loss_to_assets": 0.1, "defaulted_institutions": 0}},
            )
        filtered = self.store.list_runs(limit=1, offset=1, query="a", run_type="simulate")
        self.assertEqual(filtered["pagination"]["total"], 2)
        self.assertEqual(len(filtered["items"]), 1)
        literal_wildcard = self.store.list_runs(query="%")
        self.assertEqual(literal_wildcard["pagination"]["total"], 0)
        with self.assertRaisesRegex(ValueError, "between 1 and 100"):
            self.store.list_runs(limit=101)

    def test_run_types_extract_relevant_metrics(self):
        comparison = self.store.save_run(
            "compare",
            {"scenarios": [{"name": "Baseline"}]},
            {"results": [{"stress_test": {"system_loss_to_assets": 0.2, "defaulted_institutions": 2}}]},
        )
        reverse = self.store.save_run(
            "reverse-stress",
            {"scenario": {"name": "Reverse"}},
            {"reverse_stress": {"at_threshold": {"system_loss_to_assets": 0.3, "defaulted_institutions": 1}}},
        )
        sensitivity = self.store.save_run(
            "sensitivity",
            {"scenario": {"name": "Grid"}},
            {"summary": {"worst_case": {"system_loss_to_assets": 0.4, "defaulted_institutions": 3}}},
        )
        self.assertEqual(comparison["system_loss_to_assets"], 0.2)
        self.assertEqual(reverse["defaulted_institutions"], 1)
        self.assertEqual(sensitivity["system_loss_to_assets"], 0.4)

    def test_audit_events_are_recorded_and_listed(self):
        saved = self.store.save_run(
            "simulate",
            {"scenario": {"name": "Audit"}},
            {"stress_test": {}},
        )
        self.store.record_event("simulation.viewed", run_id=saved["id"])
        events = self.store.list_audit(limit=10)
        self.assertEqual(events["pagination"]["total"], 2)
        self.assertEqual({item["event_type"] for item in events["items"]},
                         {"simulation.created", "simulation.viewed"})

    def test_online_backup_creates_independent_database_snapshot(self):
        self.store.save_run(
            "simulate",
            {"scenario": {"name": "Backup"}},
            {"stress_test": {"system_loss_to_assets": 0.1}},
        )
        backup_path = self.store.backup(Path(self.temporary_directory.name) / "backup.sqlite3")
        restored = RunStore(backup_path)
        self.assertEqual(restored.list_runs()["pagination"]["total"], 1)
        with self.assertRaises(FileExistsError):
            self.store.backup(backup_path)
        with self.assertRaisesRegex(ValueError, "must differ"):
            self.store.backup(self.database_path)

    def test_rejects_unsupported_schema_run_type_and_non_json_values(self):
        with self.assertRaisesRegex(ValueError, "run type"):
            self.store.save_run("unknown", {}, {})
        with self.assertRaises(ValueError):
            self.store.save_run("simulate", {}, {"invalid": float("nan")})
        self.assertIsNone(self.store.get_run("../traversal"))


if __name__ == "__main__":
    unittest.main()
