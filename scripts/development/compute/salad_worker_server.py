"""HTTP bridge between Salad's queue binary and the single-slot worker."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scripts.development.compute.salad_contracts import SaladJobEnvelope
from scripts.development.compute.salad_worker import SaladWorker

logger = logging.getLogger(__name__)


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


def make_server(
    worker: SaladWorker, host: str = "127.0.0.1", port: int = 8080
) -> ThreadingHTTPServer:
    """Build the supervised liveness, readiness, and execution server."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/live":
                status = 200
            elif self.path == "/ready":
                status = 200 if worker.ready else 503
            else:
                status = 404
            self.send_response(status)
            self.end_headers()

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/execute":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            try:
                envelope = parse_job_envelope(self.rfile.read(length))
            except (TypeError, ValueError, json.JSONDecodeError):
                logger.exception("salad_worker_envelope_invalid")
                self.send_response(400)
                self.end_headers()
                return
            started = datetime.now(tz=UTC)
            try:
                result = worker.execute(envelope)
            except Exception:
                logger.exception("salad_worker_request_failed")
                result = worker.internal_failure(envelope, started)
                try:
                    worker.publish_result(envelope, result)
                except Exception:
                    logger.exception("salad_worker_result_publish_failed")
            body = result.model_dump_json().encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format: str, *args: object) -> None:
            return

    return ThreadingHTTPServer((host, port), Handler)


def serve(worker: SaladWorker, host: str = "127.0.0.1", port: int = 8080) -> None:
    """Serve until the native worker supervisor terminates this process."""
    make_server(worker, host, port).serve_forever()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    serve(SaladWorker())
