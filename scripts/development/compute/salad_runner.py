"""Persistent GitHub runner supervisor for one Salad container instance."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_ROOT = Path("/opt/actions-runner")
_UNHEALTHY = Path("/run/salad-runner-unhealthy")


class Supervisor:
    """Register once, run persistently, and quarantine failed cleanup."""

    def __init__(self) -> None:
        self.repository = os.environ.get("GITHUB_REPOSITORY", "")
        self.slot = os.environ.get("SALAD_RUNNER_SLOT", "")
        self.role = os.environ.get("SALAD_RUNNER_ROLE", "")
        self.instance = os.environ.get("SALAD_INSTANCE_ID", "unknown")
        self.broker = os.environ.get("SALAD_RUNNER_BROKER_URL", "").rstrip("/")
        self.bootstrap = os.environ.pop("SALAD_RUNNER_BOOTSTRAP_TOKEN", "")
        self.process: subprocess.Popen[bytes] | None = None
        if (
            self.repository.count("/") != 1
            or self.slot not in {"a", "b"}
            or self.role not in {"core", "burst"}
            or not self.broker.startswith("https://")
            or not self.bootstrap
        ):
            raise RuntimeError("SALAD_RUNNER_CONFIGURATION_INVALID")

    @property
    def ready(self) -> bool:
        return (
            self.process is not None
            and self.process.poll() is None
            and not _UNHEALTHY.exists()
        )

    def run(self) -> int:
        _UNHEALTHY.unlink(missing_ok=True)
        if not (_ROOT / ".runner").exists():
            self._configure(self._registration_token())
        environment = os.environ.copy()
        environment.pop("SALAD_RUNNER_BOOTSTRAP_TOKEN", None)
        environment.update(
            {
                "ACTIONS_RUNNER_HOOK_JOB_STARTED": "/opt/runner-hooks/bounded-clean",
                "ACTIONS_RUNNER_HOOK_JOB_COMPLETED": "/opt/runner-hooks/bounded-clean",
                "UV_NO_SYNC": "1",
                "UV_CACHE_DIR": "/cache/uv",
                "XDG_CACHE_HOME": "/cache/xdg",
                "NUMBA_CACHE_DIR": "/cache/numba",
                "GS_CACHE_FILE_PATH": "/cache/genesis",
                "QD_OFFLINE_CACHE_FILE_PATH": "/cache/quadrants",
            }
        )
        self.process = subprocess.Popen(
            (str(_ROOT / "run.sh"),),
            cwd=_ROOT,
            env=environment,
            user=10001,
            group=10001,
        )
        while self.process.poll() is None:
            if _UNHEALTHY.exists():
                self.process.terminate()
                try:
                    self.process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                return 70
            time.sleep(1)
        return self.process.returncode or 0

    def stop(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)

    def _registration_token(self) -> str:
        request = Request(
            f"{self.broker}/v1/registration",
            data=json.dumps(
                {"repository": self.repository, "slot": self.slot, "role": self.role}
            ).encode(),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.bootstrap}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:
                payload = json.loads(response.read())
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            raise RuntimeError("SALAD_RUNNER_REGISTRATION_UNAVAILABLE") from error
        token = payload.get("token") if isinstance(payload, dict) else None
        if not isinstance(token, str) or not token:
            raise RuntimeError("SALAD_RUNNER_REGISTRATION_INVALID")
        return token

    def _configure(self, token: str) -> None:
        name = f"salad-{self.slot}-{self.role}-{self.instance}"[:64]
        result = subprocess.run(
            (
                str(_ROOT / "config.sh"),
                "--unattended",
                "--disableupdate",
                "--url",
                f"https://github.com/{self.repository}",
                "--token",
                token,
                "--name",
                name,
                "--labels",
                f"salad-ci,salad-ci-{self.slot}",
                "--work",
                "_work",
            ),
            cwd=_ROOT,
            check=False,
            user=10001,
            group=10001,
        )
        if result.returncode:
            raise RuntimeError("SALAD_RUNNER_CONFIGURATION_FAILED")


def main() -> None:
    supervisor = Supervisor()

    class Health(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(
                200 if self.path == "/ready" and supervisor.ready else 503
            )
            self.end_headers()

        def log_message(self, _format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 8080), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: supervisor.stop())
    raise SystemExit(supervisor.run())


if __name__ == "__main__":
    main()
