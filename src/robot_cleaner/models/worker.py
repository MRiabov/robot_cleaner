"""JSONL subprocess boundary for separately executed proposal workers."""

import base64
import json
from os import environ, pathsep
from pathlib import Path
import subprocess
from dataclasses import dataclass

from robot_cleaner.domain.proposals import (
    PaneProposalEnvelope,
    PaneProposalRequest,
    ProposalProviderFailure,
    ProviderFailureReason,
)
from robot_cleaner.models.protocol import CameraFrame, PaneProposalResult


@dataclass(frozen=True)
class SubprocessPaneProposalProvider:
    """Send one bounded request to an isolated worker and locally validate its output."""

    command: tuple[str, ...]
    timeout_s: float = 20.0
    provider_id: str = "subprocess-worker"

    def propose(
        self, request: PaneProposalRequest, image: CameraFrame
    ) -> PaneProposalResult:
        """Invoke one non-streaming JSONL worker request without shell interpolation."""
        message = json.dumps(
            {
                "request": request.model_dump(mode="json"),
                "image": {
                    "media_type": image.media_type,
                    "data_base64": base64.b64encode(image.data).decode("ascii"),
                },
            }
        )
        try:
            completed = subprocess.run(
                self.command,
                input=message + "\n",
                capture_output=True,
                check=False,
                encoding="utf-8",
                timeout=self.timeout_s,
                env=_worker_environment(),
            )
        except subprocess.TimeoutExpired:
            return _failure(
                request, self.provider_id, ProviderFailureReason.TIMEOUT, True
            )
        except OSError:
            return _failure(
                request, self.provider_id, ProviderFailureReason.UNAVAILABLE, True
            )
        if completed.returncode != 0:
            return _failure(
                request, self.provider_id, ProviderFailureReason.UNAVAILABLE, False
            )
        try:
            proposal = PaneProposalEnvelope.model_validate_json(completed.stdout)
        except ValueError:
            return _failure(
                request, self.provider_id, ProviderFailureReason.INVALID_RESPONSE, False
            )
        return proposal


def _failure(
    request: PaneProposalRequest,
    provider_id: str,
    reason: ProviderFailureReason,
    retryable: bool,
) -> ProposalProviderFailure:
    return ProposalProviderFailure(
        request_id=request.request_id,
        provider_id=provider_id,
        reason=reason,
        retryable=retryable,
        detail="subprocess pane-proposal worker did not return a valid response",
    )


def _worker_environment() -> dict[str, str]:
    """Ensure an editable task worktree launches the worker from its current source."""
    environment = dict(environ)
    source_root = str(Path(__file__).parents[2])
    existing = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = (
        source_root if not existing else f"{source_root}{pathsep}{existing}"
    )
    return environment
