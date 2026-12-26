"""Dependency-free local HTTP server for the STABLE dashboard and JSON API."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .service import (
    compare_payload,
    demo_payload,
    reverse_stress_payload,
    run_payload,
    sensitivity_payload,
)

WEB_ROOT = Path(__file__).with_name("web")
MAX_BODY_BYTES = 1_000_000
MAX_JSON_DEPTH = 64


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
        path = urlparse(self.path).path
        if path == "/api/health":
            self._json(200, {"status": "ok", "service": "STABLE", "version": "1.0.0"})
            return
        if path == "/api/demo":
            self._json(200, demo_payload())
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

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path not in {"/api/simulate", "/api/compare", "/api/reverse-stress", "/api/sensitivity"}:
            self._json(404, {"error": "not_found", "message": "The requested resource was not found."})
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
            if path == "/api/compare":
                result = compare_payload(payload)
            elif path == "/api/reverse-stress":
                result = reverse_stress_payload(payload)
            elif path == "/api/sensitivity":
                result = sensitivity_payload(payload)
            else:
                result = run_payload(payload)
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
                        "object members or non-finite numeric constants."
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
        self._json(200, result)


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    if not 0 <= port <= 65535:
        raise ValueError("port must be between 0 and 65535")
    server = ThreadingHTTPServer((host, port), StableRequestHandler)
    server.daemon_threads = True
    print(f"STABLE dashboard running at http://{host}:{server.server_address[1]}")
    print("Press Ctrl+C to stop. Keep this demo server on a trusted network.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down STABLE...")
    finally:
        server.server_close()
