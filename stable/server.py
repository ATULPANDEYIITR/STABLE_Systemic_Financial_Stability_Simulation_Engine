"""Dependency-free local HTTP server for the STABLE dashboard and JSON API."""

from __future__ import annotations

import hmac
import ipaddress
import json
import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .service import (
    compare_payload,
    demo_payload,
    reverse_stress_payload,
    run_payload,
    sensitivity_payload,
)
from .storage import RunStore

WEB_ROOT = Path(__file__).with_name("web")
MAX_BODY_BYTES = 1_000_000
MAX_JSON_DEPTH = 64
MAX_CONCURRENT_REQUESTS = 32
SOCKET_TIMEOUT_SECONDS = 15


def _is_loopback_host(host: str) -> bool:
    if host.casefold() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server with a fixed worker budget and bounded backlog."""

    daemon_threads = True
    request_queue_size = 64

    def __init__(
        self,
        server_address,
        RequestHandlerClass,
        *,
        max_workers: int = MAX_CONCURRENT_REQUESTS,
    ):
        if isinstance(max_workers, bool) or not isinstance(max_workers, int) or max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        self._worker_slots = threading.BoundedSemaphore(max_workers)
        super().__init__(server_address, RequestHandlerClass)

    def process_request(self, request, client_address):
        if not self._worker_slots.acquire(blocking=False):
            try:
                request.sendall(
                    b"HTTP/1.1 503 Service Unavailable\\r\\n"
                    b"Connection: close\\r\\n"
                    b"Retry-After: 1\\r\\n"
                    b"Content-Length: 0\\r\\n\\r\\n"
                )
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._worker_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._worker_slots.release()


class _InvalidJSONPayload(ValueError):
    """Raised when JSON contains duplicate object members or non-standard constants."""


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise _InvalidJSONPayload(f"duplicate JSON object member: {key}")
        result[key] = value
    return result


def _reject_non_standard_constant(token: str):
    raise _InvalidJSONPayload(f"non-standard JSON numeric constant: {token}")


def _validate_json_depth(value: object) -> None:
    """Reject valid JSON documents nested deeper than the supported limit."""
    pending = [(value, 0)]
    while pending:
        current, depth = pending.pop()
        if depth > MAX_JSON_DEPTH:
            raise _InvalidJSONPayload(
                f"JSON nesting exceeds the maximum depth of {MAX_JSON_DEPTH}"
            )
        if isinstance(current, dict):
            pending.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            pending.extend((item, depth + 1) for item in current)


class StableRequestHandler(BaseHTTPRequestHandler):
    server_version = "STABLE/1.0"
    sys_version = ""

    def setup(self) -> None:
        self.request.settimeout(SOCKET_TIMEOUT_SECONDS)
        super().setup()

    def log_message(self, _format: str, *_args) -> None:
        # Avoid logging request bodies, query strings, or user-supplied identifiers.
        return

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: dict) -> None:
        body = json.dumps(data, separators=(",", ":"), allow_nan=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        store = getattr(self.server, "run_store", None)
        if path == "/api/health":
            try:
                ready = bool(store and store.ping())
            except sqlite3.Error:
                ready = False
            self._json(
                200 if ready else 503,
                {
                    "status": "ok" if ready else "degraded",
                    "service": "STABLE",
                    "version": "1.0.0",
                    "storage": "ready" if ready else "unavailable",
                },
            )
            return
        if path == "/api/auth/status":
            self._json(
                200,
                {"authentication_required": bool(getattr(self.server, "api_token", None))},
            )
            return
        if path == "/api/demo":
            self._json(200, demo_payload())
            return
        if path == "/api/runs" or path == "/api/audit" or path.startswith("/api/runs/"):
            if not self._authorized():
                return
            if store is None:
                self._json(503, {"error": "storage_unavailable", "message": "Run history storage is unavailable."})
                return
            try:
                query = parse_qs(parsed.query, keep_blank_values=True, strict_parsing=False)
                if path == "/api/runs":
                    limit = int(query.get("limit", ["20"])[0])
                    offset = int(query.get("offset", ["0"])[0])
                    run_type = query.get("type", [None])[0] or None
                    search = query.get("q", [None])[0]
                    result = store.list_runs(limit=limit, offset=offset, run_type=run_type, query=search)
                    store.record_event("simulation.history.listed", details={"limit": limit, "offset": offset})
                    self._json(200, result)
                    return
                if path == "/api/audit":
                    limit = int(query.get("limit", ["50"])[0])
                    offset = int(query.get("offset", ["0"])[0])
                    self._json(200, store.list_audit(limit=limit, offset=offset))
                    return
                run_id = path.rsplit("/", 1)[-1]
                record = store.get_run(run_id)
                if record is None:
                    self._json(404, {"error": "not_found", "message": "The requested run was not found."})
                    return
                store.record_event("simulation.viewed", run_id=run_id)
                self._json(200, record)
                return
            except ValueError as error:
                self._json(400, {"error": "invalid_input", "message": str(error)})
                return
            except sqlite3.Error:
                self._json(503, {"error": "storage_unavailable", "message": "Run history storage is temporarily unavailable."})
                return
        if path == "/":
            target = WEB_ROOT / "index.html"
        elif path in {"/app.js", "/styles.css"}:
            target = WEB_ROOT / path.lstrip("/")
        else:
            self._json(404, {"error": "not_found", "message": "The requested resource was not found."})
            return
        try:
            body = target.read_bytes()
        except OSError:
            self._json(500, {"error": "asset_unavailable", "message": "A dashboard asset could not be loaded."})
            return
        content_type = "text/html; charset=utf-8" if target.suffix == ".html" else (
            "text/javascript; charset=utf-8" if target.suffix == ".js" else "text/css; charset=utf-8"
        )
        self._send(200, body, content_type)

    def _authorized(self) -> bool:
        expected = getattr(self.server, "api_token", None)
        if not expected:
            return True
        authorization = self.headers.get("Authorization", "")
        scheme, separator, supplied = authorization.partition(" ")
        if separator and scheme.lower() == "bearer" and hmac.compare_digest(supplied, expected):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", "Bearer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        run_types = {
            "/api/simulate": ("simulate", run_payload),
            "/api/compare": ("compare", compare_payload),
            "/api/reverse-stress": ("reverse-stress", reverse_stress_payload),
            "/api/sensitivity": ("sensitivity", sensitivity_payload),
        }
        if path not in run_types:
            self._json(404, {"error": "not_found", "message": "The requested resource was not found."})
            return
        if not self._authorized():
            return
        store = getattr(self.server, "run_store", None)
        if store is None:
            self._json(503, {"error": "storage_unavailable", "message": "Run history storage is unavailable."})
            return
        media_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            self._json(415, {"error": "unsupported_media_type", "message": "Send an application/json request."})
            return
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY_BYTES:
            self._json(413, {"error": "invalid_body_size", "message": "Request body must be at most 1 MB."})
            return
        try:
            raw = self.rfile.read(length)
            payload = json.loads(
                raw.decode("utf-8"),
                object_pairs_hook=_unique_json_object,
                parse_constant=_reject_non_standard_constant,
            )
            _validate_json_depth(payload)
            run_type, handler = run_types[path]
            result = handler(payload)
        except (
            UnicodeDecodeError,
            json.JSONDecodeError,
            _InvalidJSONPayload,
            RecursionError,
        ):
            self._json(
                400,
                {
                    "error": "invalid_json",
                    "message": (
                        "Request body must be well-formed UTF-8 JSON without duplicate "
                        "object members or non-finite numeric constants, and nested no "
                        "deeper than 64 levels."
                    ),
                },
            )
            return
        except (TypeError, ValueError) as error:
            self._json(400, {"error": "invalid_input", "message": str(error)})
            return
        except (ArithmeticError, OverflowError):
            self._json(422, {"error": "calculation_error", "message": "The simulation could not be calculated from these inputs."})
            return
        try:
            summary = store.save_run(run_type, payload, result)
        except (sqlite3.Error, OSError, ValueError):
            self._json(503, {"error": "storage_unavailable", "message": "The result could not be saved to run history."})
            return
        result["run"] = summary
        self._json(200, result)


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    if not 0 <= port <= 65535:
        raise ValueError("port must be between 0 and 65535")
    api_token = os.getenv("STABLE_API_TOKEN", "")
    if api_token and len(api_token) < 32:
        raise ValueError("STABLE_API_TOKEN must contain at least 32 characters")
    if not api_token and not _is_loopback_host(host):
        raise ValueError(
            "STABLE_API_TOKEN is required when STABLE_HOST binds to a non-loopback address"
        )
    database_path = os.getenv("STABLE_DB_PATH", "data/stable.sqlite3")
    store = RunStore(database_path)
    server = BoundedThreadingHTTPServer((host, port), StableRequestHandler)
    server.run_store = store
    server.api_token = api_token or None
    print(f"STABLE dashboard running at http://{host}:{server.server_address[1]}")
    print("Press Ctrl+C to stop. Keep this demo server on a trusted network.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down STABLE...")
    finally:
        server.server_close()
