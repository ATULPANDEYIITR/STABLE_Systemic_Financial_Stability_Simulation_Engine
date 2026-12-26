import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from stable.server import StableRequestHandler
from stable.service import demo_payload


class ServerIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), StableRequestHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_dashboard_uses_external_assets_compatible_with_csp(self):
        with urlopen(self.base_url, timeout=2) as response:
            html = response.read().decode("utf-8")
            self.assertIn('<link rel="stylesheet" href="/styles.css">', html)
            self.assertIn('<script src="/app.js" defer></script>', html)
            self.assertNotIn("<style", html)
            self.assertNotIn("<script>", html)

    def test_dashboard_assets_are_served(self):
        for path, expected_type in (("/app.js", "text/javascript"), ("/styles.css", "text/css")):
            with urlopen(self.base_url + path, timeout=2) as response:
                self.assertIn(expected_type, response.headers["Content-Type"])
                self.assertGreater(len(response.read()), 100)

    def test_health_endpoint(self):
        with urlopen(f"{self.base_url}/api/health", timeout=2) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_dashboard_is_served(self):
        with urlopen(self.base_url, timeout=2) as response:
            body = response.read().decode("utf-8")
            self.assertIn("Financial stability", body)
            self.assertIn("Content-Security-Policy", response.headers)

    def test_simulation_api(self):
        payload = demo_payload()
        payload["monte_carlo"]["runs"] = 5
        request = Request(
            f"{self.base_url}/api/simulate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(result["monte_carlo"]["runs"], 5)

    def test_scenario_comparison_endpoint(self):
        payload = demo_payload()
        payload["scenarios"] = [
            payload["scenario"],
            {
                **payload["scenario"],
                "name": "Facility-supported",
                "liquidity_facility_coverage": 0.75,
            },
        ]
        payload["monte_carlo"]["runs"] = 5
        request = Request(
            f"{self.base_url}/api/compare",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(len(result["comparison"]), 2)
            self.assertTrue(result["monte_carlo"]["common_random_numbers"])

    def test_reverse_stress_endpoint(self):
        payload = demo_payload()
        payload["scenario"] = {
            "name": "HTTP reverse stress",
            "asset_loss_rate": 0.0,
            "funding_outflow_rate": 0.0,
            "recovery_rate": 0.4,
            "fire_sale_haircut": 0.2,
        }
        payload["target"] = {"defaulted_institutions": 1}
        request = Request(
            f"{self.base_url}/api/reverse-stress",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertIn("reverse_stress", result)
            self.assertIn("attainable", result["reverse_stress"])

    def test_sensitivity_surface_endpoint(self):
        payload = demo_payload()
        payload["axes"] = {
            "asset_loss_rates": [0.0, 0.05],
            "funding_outflow_rates": [0.0, 0.10, 0.20],
        }
        request = Request(
            f"{self.base_url}/api/sensitivity",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(result["summary"]["evaluated_cells"], 6)
            self.assertEqual(len(result["rows"][0]), 3)

    def test_strict_json_rejects_ambiguous_and_malformed_documents(self):
        invalid_documents = (
            b'{"network": {}, "network": {}}',
            b'{"value": NaN}',
            b'[' * 1500 + b']' * 1500,
        )
        for document in invalid_documents:
            with self.subTest(document=document[:32]):
                request = Request(
                    f"{self.base_url}/api/simulate",
                    data=document,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as context:
                    urlopen(request, timeout=2)
                self.assertEqual(context.exception.code, 400)
                response = json.loads(context.exception.read())
                self.assertEqual(response["error"], "invalid_json")

    def test_wrong_content_type_is_rejected(self):
        request = Request(
            f"{self.base_url}/api/simulate", data=b"{}",
            headers={"Content-Type": "text/plain"}, method="POST",
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(request, timeout=2)
        self.assertEqual(context.exception.code, 415)


if __name__ == "__main__":
    unittest.main()
