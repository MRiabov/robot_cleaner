"""Ephemeral GitHub Actions runner supervisor for one warm Salad instance."""

from __future__ import annotations

import json
import logging
import os
import shutil
import signal
import subprocess
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)

_ADMIN_TOKEN_ENV = "SALAD_GITHUB_RUNNER_ADMIN_TOKEN"
_CONFIG_FILES = (".credentials", ".credentials_rsaparams", ".runner")


class HttpResponse(Protocol):
    status: int

    def read(self) -> bytes: ...

    def __enter__(self) -> HttpResponse: ...

    def __exit__(self, *exc_info: object) -> None: ...


OpenUrl = Callable[..., HttpResponse]
RunCommand = Callable[..., subprocess.CompletedProcess[bytes]]


class SaladActionsRunner:
    """Register one ephemeral runner, execute one job, clean it, and repeat."""

    def __init__(
        self,
        *,
        repository: str,
        slot: str,
        instance_id: str,
        admin_token: str,
        runner_root: Path = Path("/opt/actions-runner"),
        opener: OpenUrl = urlopen,
        run_command: RunCommand = subprocess.run,
    ) -> None:
        if not repository or "/" not in repository:
            raise ValueError("SALAD_ACTIONS_REPOSITORY_INVALID")
        if slot not in {"a", "b"}:
            raise ValueError("SALAD_ACTIONS_SLOT_INVALID")
        if not instance_id or not admin_token:
            raise ValueError("SALAD_ACTIONS_CREDENTIAL_INVALID")
        self.repository = repository
        self.slot = slot
        self.instance_id = instance_id
        self.admin_token = admin_token
        self.runner_root = runner_root
        self.opener = opener
        self.run_command = run_command

    @classmethod
    def from_environment(cls) -> SaladActionsRunner:
        """Consume privileged bootstrap authority before any job child exists."""
        admin_token = os.environ.pop(_ADMIN_TOKEN_ENV, "")
        return cls(
            repository=os.environ.get("GITHUB_REPOSITORY", ""),
            slot=os.environ.get("SALAD_RUNNER_SLOT", ""),
            instance_id=(
                os.environ.get("SALAD_INSTANCE_ID")
                or os.environ.get("SALAD_MACHINE_ID")
                or "unknown-instance"
            ),
            admin_token=admin_token,
        )

    def run_once(self) -> int:
        """Execute one GitHub job with fresh registration and local credentials."""
        self._clean_runner_state()
        token = self._registration_token()
        environment = self._job_environment()
        name = f"salad-{self.slot}-{self.instance_id}"
        configured = self.run_command(
            (
                str(self.runner_root / "config.sh"),
                "--unattended",
                "--ephemeral",
                "--disableupdate",
                "--replace",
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
            cwd=self.runner_root,
            env=environment,
            check=False,
            capture_output=False,
        )
        if configured.returncode != 0:
            raise RuntimeError("SALAD_ACTIONS_RUNNER_CONFIGURATION_FAILED")
        try:
            completed = self.run_command(
                (str(self.runner_root / "run.sh"),),
                cwd=self.runner_root,
                env=environment,
                check=False,
                capture_output=False,
            )
            return completed.returncode
        finally:
            self._clean_runner_state()

    def run_forever(self) -> None:
        """Remain warm and re-register after every terminal GitHub job."""
        delay = 1.0
        while True:
            try:
                code = self.run_once()
                if code:
                    logger.error("salad_actions_runner_exit code=%s", code)
                delay = 1.0
            except Exception:
                logger.exception("salad_actions_runner_cycle_failed")
                time.sleep(delay)
                delay = min(60.0, delay * 2)

    def _registration_token(self) -> str:
        request = Request(
            (
                "https://api.github.com/repos/"
                f"{self.repository}/actions/runners/registration-token"
            ),
            data=b"{}",
            method="POST",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.admin_token}",
                "Content-Type": "application/json",
                "User-Agent": "robot-cleaner-salad-runner",
                "X-GitHub-Api-Version": "2026-03-10",
            },
        )
        try:
            with self.opener(request, timeout=30) as response:
                payload = json.loads(response.read())
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            raise RuntimeError("SALAD_ACTIONS_REGISTRATION_TOKEN_FAILED") from error
        token = payload.get("token") if isinstance(payload, dict) else None
        if not isinstance(token, str) or not token:
            raise RuntimeError("SALAD_ACTIONS_REGISTRATION_TOKEN_INVALID")
        return token

    def _job_environment(self) -> dict[str, str]:
        environment = os.environ.copy()
        environment.pop(_ADMIN_TOKEN_ENV, None)
        environment.update(
            {
                "UV_NO_SYNC": "1",
                "UV_CACHE_DIR": "/cache/uv",
                "XDG_CACHE_HOME": "/cache/xdg",
                "NUMBA_CACHE_DIR": "/cache/numba",
                "GS_CACHE_FILE_PATH": "/cache/genesis",
                "QD_OFFLINE_CACHE_FILE_PATH": "/cache/quadrants",
            }
        )
        return environment

    def _clean_runner_state(self) -> None:
        for name in _CONFIG_FILES:
            (self.runner_root / name).unlink(missing_ok=True)
        work = self.runner_root / "_work"
        if work.exists():
            for child in work.iterdir():
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.unlink(missing_ok=True)


def _serve_readiness() -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200 if self.path == "/ready" else 404)
            self.end_headers()

        def log_message(self, _format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    server = _serve_readiness()
    runner = SaladActionsRunner.from_environment()

    def stop(_signum: int, _frame: object) -> None:
        server.shutdown()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    runner.run_forever()


if __name__ == "__main__":
    main()
