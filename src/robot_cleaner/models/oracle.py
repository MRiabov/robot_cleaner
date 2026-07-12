"""Ground-truth pane-selection provider for M9 evaluation baselines."""

from dataclasses import dataclass

from robot_cleaner.domain.proposals import (
    NormalizedImageBox,
    PaneCandidate,
    PaneProposalEnvelope,
    PaneProposalRequest,
    PaneSelectionContent,
    PaneSelectionDecision,
    ProposalProviderFailure,
    ProviderFailureReason,
)
from robot_cleaner.models.protocol import CameraFrame, PaneProposalResult


@dataclass(frozen=True)
class OraclePaneProposalProvider:
    """Return exact seeded scene truth through the same bounded provider protocol."""

    targets: dict[str, tuple[PaneCandidate, NormalizedImageBox]]
    revision: str = "scenario-oracle-v1"

    def propose(
        self, request: PaneProposalRequest, image: CameraFrame
    ) -> PaneProposalResult:
        """Produce a high-confidence target without reading simulator implementation."""
        del image
        target = self.targets.get(request.request_id)
        if target is None:
            return ProposalProviderFailure(
                request_id=request.request_id,
                provider_id="oracle",
                reason=ProviderFailureReason.UNAVAILABLE,
                retryable=False,
                detail="no oracle target exists for the request",
            )
        candidate, image_box = target
        return PaneProposalEnvelope(
            request_id=request.request_id,
            provider_id="oracle",
            model_revision=self.revision,
            source_observed_at_s=request.source_observed_at_s,
            content=PaneSelectionContent(
                decision=PaneSelectionDecision.SELECT,
                candidate=candidate,
                image_box=image_box,
                confidence=1.0,
                uncertainty=0.0,
            ),
        )
