"""Deterministic configurable stand-in for an unavailable external model worker."""

from dataclasses import dataclass

from robot_cleaner.domain.proposals import (
    PaneProposalEnvelope,
    PaneProposalRequest,
    PaneSelectionContent,
)
from robot_cleaner.models.protocol import CameraFrame, PaneProposalResult


@dataclass(frozen=True)
class StubPaneProposalProvider:
    """Return one configured content shape through the production provider protocol."""

    content: PaneSelectionContent
    model_revision: str = "stub-worker-v1"

    def propose(
        self, request: PaneProposalRequest, image: CameraFrame
    ) -> PaneProposalResult:
        """Exercise policy serialization and outcome paths without network inference."""
        del image
        return PaneProposalEnvelope(
            request_id=request.request_id,
            provider_id="stub-worker",
            model_revision=self.model_revision,
            source_observed_at_s=request.source_observed_at_s,
            content=self.content,
        )
