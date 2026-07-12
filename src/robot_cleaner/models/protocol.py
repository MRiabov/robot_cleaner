"""Provider protocol and trusted in-memory camera-frame transport."""

from dataclasses import dataclass
from typing import Literal, Protocol, TypeAlias

from robot_cleaner.domain.proposals import (
    PaneProposalEnvelope,
    PaneProposalRequest,
    ProposalProviderFailure,
)


ImageMediaType: TypeAlias = Literal["image/jpeg", "image/png", "image/webp"]
PaneProposalResult: TypeAlias = PaneProposalEnvelope | ProposalProviderFailure


@dataclass(frozen=True)
class CameraFrame:
    """Raw image bytes held only for one outbound model request, never telemetry."""

    media_type: ImageMediaType
    data: bytes

    def __post_init__(self) -> None:
        """Reject empty images before a remote request is attempted."""
        if not self.data:
            raise ValueError("camera frame data must not be empty")


class PaneProposalProvider(Protocol):
    """Interchangeable provider for bounded pane-selection proposals."""

    def propose(
        self, request: PaneProposalRequest, image: CameraFrame
    ) -> PaneProposalResult:
        """Return a proposal or typed failure without issuing a robot command."""
        ...
