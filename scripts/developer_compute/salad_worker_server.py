"""HTTP bridge between Salad's queue binary and the single-slot worker."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scripts.developer_compute.salad_contracts import SaladJobEnvelope
from scripts.developer_compute.salad_worker import SaladWorker


def safe_worker_error_code(error: Exception) -> str | None:
    """Expose only stable reason codes, never exception text from subprocesses."""
    message = str(error)
    if message.startswith("SALAD_") and all(
        character.isupper() or character.isdigit() or character == "_"
        for character in message
    ):
        return message
    return None


def parse_job_envelope(body: bytes) -> SaladJobEnvelope:
    """Validate queue JSON without losing strict JSON-to-Python coercions."""
    payload = json.loads(body)
    envelope_payload = (
        payload.get("input", payload) if isinstance(payload, dict) else payload
    )
    if isinstance(envelope_payload, str):
        encoded = envelope_payload
    else:
        encoded = json.dumps(envelope_payload)
    return SaladJobEnvelope.model_validate_json(encoded)


def serve(worker: SaladWorker, host: str = "127.0.0.1", port: int = 8080) -> None:
    """Serve readiness and queue execution endpoints."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200 if self.path == "/ready" else 404)
            self.end_headers()

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/execute":
                self.send_response(404)
                self.end_headers()
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                result = worker.execute(parse_job_envelope(self.rfile.read(length)))
            except Exception as error:
                error_code = safe_worker_error_code(error)
                print(
                    json.dumps(
                        {
                            "event": "salad_worker_request_failed",
                            "error_type": type(error).__name__,
                            **({"error_code": error_code} if error_code else {}),
                        },
                        sort_keys=True,
                    ),
                    flush=True,
                )
                self.send_response(503)
                self.end_headers()
                return
            body = result.model_dump_json().encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format: str, *args: object) -> None:
            return

    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    serve(SaladWorker())
