"""Persistent GitHub runner supervisor for one Salad instance."""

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
_CLEAN = Path("/opt/runner-hooks/bounded-clean.sh")
_UNHEALTHY = Path("/run/salad-runner/unhealthy")
_BUSY = Path("/run/salad-runner/busy")


class Supervisor:
    def __init__(self) -> None:
        self.repository = os.getenv("GITHUB_REPOSITORY", "")
        self.slot = os.getenv("SALAD_RUNNER_SLOT", "")
        self.role = os.getenv("SALAD_RUNNER_ROLE", "")
        self.instance = os.getenv("SALAD_INSTANCE_ID", "unknown")
        self.admin = os.environ.pop("GITHUB_RUNNER_ADMIN_TOKEN", "")
        self.process: subprocess.Popen[bytes] | None = None
        if not (
            self.repository.count("/") == 1
            and self.slot in "ab"
            and self.role in {"core", "burst"}
            and self.admin
        ):
            raise RuntimeError("SALAD_RUNNER_CONFIGURATION_INVALID")

    def run(self) -> int:
        _UNHEALTHY.unlink(missing_ok=True)
        _BUSY.unlink(missing_ok=True)
        if not (_ROOT / ".runner").exists():
            self._configure(self._token())
        if self._preflight():
            raise RuntimeError("SALAD_RUNNER_CLEANUP_FAILED")
        environment = os.environ.copy()
        environment.update(
            HOME=str(_ROOT),
            ACTIONS_RUNNER_HOOK_JOB_STARTED="/opt/runner-hooks/mark-busy.sh",
            ACTIONS_RUNNER_HOOK_JOB_COMPLETED="/opt/runner-hooks/bounded-clean.sh",
            UV_NO_SYNC="1",
            UV_CACHE_DIR="/cache/uv",
            XDG_CACHE_HOME="/cache/xdg",
            NUMBA_CACHE_DIR="/cache/numba",
            GS_CACHE_FILE_PATH="/cache/genesis",
            QD_OFFLINE_CACHE_FILE_PATH="/cache/quadrants",
            QD_OFFLINE_CACHE="1",
            QD_OFFLINE_CACHE_CLEANING_POLICY="never",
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

    def _preflight(self) -> int:
        return subprocess.run((str(_CLEAN),), timeout=60).returncode

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)

    def _token(self) -> str:
        request = Request(
            f"https://api.github.com/repos/{self.repository}/actions/runners/registration-token",
            data=b"{}",
            method="POST",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.admin}",
                "User-Agent": "robot-cleaner-salad-runner",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:
                token = json.loads(response.read()).get("token")
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            raise RuntimeError("SALAD_RUNNER_REGISTRATION_UNAVAILABLE") from error
        if not isinstance(token, str) or not token:
            raise RuntimeError("SALAD_RUNNER_REGISTRATION_INVALID")
        self.admin = ""
        return token

    def _configure(self, token: str) -> None:
        command = (
            str(_ROOT / "config.sh"),
            "--unattended",
            "--disableupdate",
            "--url",
            f"https://github.com/{self.repository}",
            "--token",
            token,
            "--name",
            f"salad-{self.slot}-{self.role}-{self.instance}"[:64],
            "--labels",
            f"salad-ci,salad-ci-{self.slot}",
            "--work",
            "_work",
        )
        environment = {**os.environ, "HOME": str(_ROOT)}
        if subprocess.run(
            command, cwd=_ROOT, env=environment, user=10001, group=10001
        ).returncode:
            raise RuntimeError("SALAD_RUNNER_CONFIGURATION_FAILED")


def main() -> None:
    supervisor = Supervisor()

    class Health(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            live = bool(supervisor.process and supervisor.process.poll() is None)
            healthy = live and not _UNHEALTHY.exists()
            self.send_response(
                200
                if (self.path == "/live" and healthy)
                or (self.path == "/ready" and healthy and not _BUSY.exists())
                else 503
            )
            self.end_headers()

        def log_message(self, *_: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 8080), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: supervisor.stop())
    raise SystemExit(supervisor.run())


if __name__ == "__main__":
    main()
