import unittest

from stable.service import demo_payload, run_payload


class ServiceTests(unittest.TestCase):
    def test_demo_payload_runs(self):
        report = run_payload(demo_payload())
        self.assertIn("stress_test", report)
        self.assertIn("monte_carlo", report)
        self.assertEqual(report["monte_carlo"]["runs"], 500)

    def test_invalid_network_type_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "network must be an object"):
            run_payload({"network": [], "scenario": {}})

    def test_boolean_exposure_is_not_accepted(self):
        payload = demo_payload()
        payload["network"]["exposures"][0][1] = True
        with self.assertRaisesRegex(ValueError, "numeric matrix"):
            run_payload(payload)


if __name__ == "__main__":
    unittest.main()
