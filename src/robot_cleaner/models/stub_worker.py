"""Executable deterministic JSONL worker used to exercise the M9 process boundary."""

import argparse
import base64
import json
import sys
from typing import cast

from robot_cleaner.domain.proposals import (
    NormalizedImageBox,
    PaneProposalEnvelope,
    PaneProposalRequest,
    PaneSelectionContent,
    PaneSelectionDecision,
)
from robot_cleaner.models.protocol import CameraFrame, ImageMediaType


def main() -> None:
    """Read one request line and write exactly one schema-valid response line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-decision",
        action="store_true",
        help="Return NO_DECISION for every request.",
    )
    parser.add_argument("--confidence", type=float, default=0.95)
    parser.add_argument("--uncertainty", type=float, default=0.05)
    arguments = parser.parse_args()
    line = sys.stdin.readline()
    if not line:
        raise ValueError("stub worker requires one JSONL request")
    payload = json.loads(line)
    request = PaneProposalRequest.model_validate_json(json.dumps(payload["request"]))
    _validate_image(payload["image"])
    selected = not arguments.no_decision
    content = PaneSelectionContent(
        decision=(
            PaneSelectionDecision.SELECT
            if selected
            else PaneSelectionDecision.NO_DECISION
        ),
        candidate=request.planned_target if selected else None,
        image_box=(
            NormalizedImageBox(left=0.2, top=0.1, width=0.5, height=0.6)
            if selected
            else None
        ),
        confidence=arguments.confidence,
        uncertainty=arguments.uncertainty,
    )
    response = PaneProposalEnvelope(
        request_id=request.request_id,
        provider_id="stub-worker",
        model_revision="stub-worker-v1",
        source_observed_at_s=request.source_observed_at_s,
        content=content,
    )
    sys.stdout.write(response.model_dump_json() + "\n")


def _validate_image(value: object) -> None:
    if not isinstance(value, dict):
        raise ValueError("worker image must be an object")
    image = cast(dict[str, object], value)
    media_type = image.get("media_type")
    data_base64 = image.get("data_base64")
    if not isinstance(media_type, str) or not isinstance(data_base64, str):
        raise ValueError("worker image metadata is invalid")
    if media_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise ValueError("worker image media type is unsupported")
    CameraFrame(
        media_type=cast(ImageMediaType, media_type),
        data=base64.b64decode(data_base64, validate=True),
    )


if __name__ == "__main__":
    main()
