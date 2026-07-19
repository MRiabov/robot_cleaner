"""HTTP bridge between Salad's queue binary and the single-slot worker."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scripts.developer_compute.salad_contracts import SaladJobEnvelope
from scripts.developer_compute.salad_worker import SaladWorker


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
                payload = json.loads(self.rfile.read(length))
                envelope_payload = payload.get("input", payload)
                result = worker.execute(
                    SaladJobEnvelope.model_validate(envelope_payload)
                )
            except Exception:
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
