import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

from stable.server import (
    SlidingWindowRateLimiter,
    StableRequestHandler,
    _is_loopback_host,
    _load_rate_limiter,
)
from stable.service import demo_payload
from stable.storage import RunStore


class SlidingWindowRateLimiterTests(unittest.TestCase):
    def test_enforces_sliding_window_and_isolates_clients(self):
        now = [100.0]
        limiter = SlidingWindowRateLimiter(2, 10, clock=lambda: now[0])

        self.assertEqual(limiter.check("192.0.2.1"), (True, 0))
        self.assertEqual(limiter.check("192.0.2.1"), (True, 0))
        allowed, retry_after = limiter.check("192.0.2.1")
        self.assertFalse(allowed)
        self.assertEqual(retry_after, 10)
        self.assertEqual(limiter.check("192.0.2.2"), (True, 0))

        now[0] = 110.0
        self.assertEqual(limiter.check("192.0.2.1"), (True, 0))

    def test_client_state_is_bounded_and_zero_disables_limiting(self):
        now = [10.0]
        limiter = SlidingWindowRateLimiter(
            1, 60, max_clients=2, clock=lambda: now[0]
        )
        self.assertEqual(limiter.check("client-a"), (True, 0))
        self.assertEqual(limiter.check("client-b"), (True, 0))
        self.assertEqual(limiter.check("client-c"), (True, 0))
        self.assertLessEqual(len(limiter._buckets), 2)

        disabled = SlidingWindowRateLimiter(0, 60)
        self.assertEqual(disabled.check("client-a"), (True, 0))
        self.assertEqual(disabled.check("client-a"), (True, 0))

    def test_rejects_invalid_configuration(self):
        with self.assertRaisesRegex(ValueError, "max_requests"):
            SlidingWindowRateLimiter(-1, 60)
        with self.assertRaisesRegex(ValueError, "max_requests"):
            SlidingWindowRateLimiter(1_001, 60)
        with self.assertRaisesRegex(ValueError, "window_seconds"):
            SlidingWindowRateLimiter(5, 0)

    def test_concurrent_requests_cannot_exceed_the_limit(self):
        limiter = SlidingWindowRateLimiter(5, 60)
        with ThreadPoolExecutor(max_workers=16) as executor:
            results = list(executor.map(limiter.check, ["same-client"] * 64))
        self.assertEqual(sum(allowed for allowed, _ in results), 5)


class ServerConfigurationTests(unittest.TestCase):
    def test_rate_limit_environment_is_loaded_and_validated(self):
        from unittest.mock import patch

        with patch.dict(
            "os.environ",
            {
                "STABLE_RATE_LIMIT_REQUESTS": "7",
                "STABLE_RATE_LIMIT_WINDOW_SECONDS": "30",
            },
        ):
            limiter = _load_rate_limiter()
        self.assertEqual(limiter.max_requests, 7)
        self.assertEqual(limiter.window_seconds, 30)

        with patch.dict("os.environ", {"STABLE_RATE_LIMIT_REQUESTS": "invalid"}):
            with self.assertRaisesRegex(ValueError, "must be integers"):
                _load_rate_limiter()

    def test_loopback_host_detection(self):
        self.assertTrue(_is_loopback_host("127.0.0.1"))
        self.assertTrue(_is_loopback_host("::1"))
        self.assertTrue(_is_loopback_host("localhost"))
        self.assertFalse(_is_loopback_host("0.0.0.0"))
        self.assertFalse(_is_loopback_host("192.168.1.10"))
        self.assertFalse(_is_loopback_host("stable.example.com"))

    def test_non_loopback_bind_requires_api_token(self):
        from unittest.mock import patch

        with patch.dict(
            "os.environ",
            {"STABLE_API_TOKEN": "", "STABLE_DB_PATH": "/tmp/stable-test-no-start.sqlite3"},
        ):
            from stable.server import serve

            with self.assertRaisesRegex(ValueError, "required.*non-loopback"):
                serve("0.0.0.0", 0)


class ServerIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_directory = tempfile.TemporaryDirectory()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), StableRequestHandler)
        cls.server.run_store = RunStore(Path(cls.temp_directory.name) / "test.sqlite3")
        cls.server.api_token = None
        cls.server.rate_limiter = SlidingWindowRateLimiter(0, 60)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.temp_directory.cleanup()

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

    def test_successful_simulation_is_persisted_and_retrievable(self):
        with urlopen(f"{self.base_url}/api/runs?limit=100", timeout=2) as response:
            before = json.loads(response.read())["pagination"]["total"]
        payload = demo_payload()
        payload["monte_carlo"]["runs"] = 3
        request = Request(
            f"{self.base_url}/api/simulate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read())
        self.assertEqual(result["run"]["run_type"], "simulate")
        run_id = result["run"]["id"]
        with urlopen(f"{self.base_url}/api/runs?limit=100", timeout=2) as response:
            history = json.loads(response.read())
        self.assertEqual(history["pagination"]["total"], before + 1)
        self.assertIn(run_id, [item["id"] for item in history["items"]])
        with urlopen(f"{self.base_url}/api/runs/{run_id}", timeout=2) as response:
            stored = json.loads(response.read())
        self.assertEqual(stored["inputs"]["monte_carlo"]["runs"], 3)
        self.assertEqual(stored["result"]["stress_test"]["institution_count"], 5)
        with urlopen(f"{self.base_url}/api/audit?limit=100", timeout=2) as response:
            audit = json.loads(response.read())
        self.assertTrue(
            any(
                item["event_type"] == "simulation.created" and item["run_id"] == run_id
                for item in audit["items"]
            )
        )

    def test_bearer_token_protects_compute_and_history_routes(self):
        self.server.api_token = "t" * 48
        try:
            payload = demo_payload()
            payload["monte_carlo"]["runs"] = 2
            body = json.dumps(payload).encode("utf-8")
            request = Request(
                f"{self.base_url}/api/simulate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(HTTPError) as denied:
                urlopen(request, timeout=2)
            self.assertEqual(denied.exception.code, 401)

            authorized = Request(
                f"{self.base_url}/api/simulate",
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + self.server.api_token,
                },
                method="POST",
            )
            with urlopen(authorized, timeout=5) as response:
                result = json.loads(response.read())
            self.assertIn("run", result)
            history_request = Request(
                f"{self.base_url}/api/runs",
                headers={"Authorization": "Bearer " + self.server.api_token},
            )
            with urlopen(history_request, timeout=2) as response:
                self.assertEqual(json.loads(response.read())["pagination"]["total"], 1)
        finally:
            self.server.api_token = None

    def test_compute_post_returns_429_and_retry_after_when_limited(self):
        self.server.rate_limiter = SlidingWindowRateLimiter(1, 60)
        try:
            payload = demo_payload()
            payload["monte_carlo"]["runs"] = 2
            body = json.dumps(payload).encode("utf-8")

            first = Request(
                f"{self.base_url}/api/simulate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(first, timeout=5) as response:
                self.assertEqual(response.status, 200)

            second = Request(
                f"{self.base_url}/api/simulate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(HTTPError) as limited:
                urlopen(second, timeout=2)
            self.assertEqual(limited.exception.code, 429)
            self.assertGreaterEqual(int(limited.exception.headers["Retry-After"]), 1)
            error = json.loads(limited.exception.read())
            self.assertEqual(error["error"], "rate_limited")
        finally:
            self.server.rate_limiter = SlidingWindowRateLimiter(0, 60)

    def test_auth_status_and_health_report_storage_readiness(self):
        with urlopen(f"{self.base_url}/api/auth/status", timeout=2) as response:
            self.assertFalse(json.loads(response.read())["authentication_required"])
        with urlopen(f"{self.base_url}/api/health", timeout=2) as response:
            health = json.loads(response.read())
        self.assertEqual(health["storage"], "ready")

    def test_history_query_validation_and_missing_run(self):
        with self.assertRaises(HTTPError) as invalid:
            urlopen(f"{self.base_url}/api/runs?limit=500", timeout=2)
        self.assertEqual(invalid.exception.code, 400)
        with self.assertRaises(HTTPError) as missing:
            urlopen(f"{self.base_url}/api/runs/not-a-valid-id", timeout=2)
        self.assertEqual(missing.exception.code, 404)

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
