import json
import tempfile
import unittest
from argparse import Namespace
from datetime import datetime
from pathlib import Path

from stable.cli import _simulate


class CliReportTests(unittest.TestCase):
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
