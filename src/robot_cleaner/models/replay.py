"""Deterministic replay provider used for repeatable model-policy regression."""

from dataclasses import dataclass

from robot_cleaner.domain.proposals import (
    PaneProposalEnvelope,
    PaneProposalRequest,
    ProposalProviderFailure,
    ProviderFailureReason,
)
from robot_cleaner.models.protocol import CameraFrame, PaneProposalResult


@dataclass(frozen=True)
class ReplayPaneProposalProvider:
    """Return pre-recorded responses keyed by the immutable provider request ID."""

    proposals: dict[str, PaneProposalEnvelope]
    provider_id: str = "replay"

    def propose(
        self, request: PaneProposalRequest, image: CameraFrame
    ) -> PaneProposalResult:
        """Replay a result without interpreting the image or changing its contents."""
        del image
        proposal = self.proposals.get(request.request_id)
        if proposal is None:
            return ProposalProviderFailure(
                request_id=request.request_id,
                provider_id=self.provider_id,
                reason=ProviderFailureReason.UNAVAILABLE,
                retryable=False,
                detail="no replay proposal exists for the request",
            )
        return proposal
