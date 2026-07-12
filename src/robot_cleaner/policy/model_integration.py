"""M9 bridge from an authorized model selection to M5 pane geometry contracts."""

from dataclasses import dataclass

from robot_cleaner.domain.cleaning import PaneTarget
from robot_cleaner.domain.proposals import (
    PaneProposalRequest,
    ProposalAuthorization,
    ProposalOutcome,
    ProposalSafetyEvidence,
)
from robot_cleaner.models.evaluation import (
    PaneProposalEvaluationRecord,
    evaluate_pane_proposal,
)
from robot_cleaner.models.protocol import CameraFrame, PaneProposalProvider
from robot_cleaner.policy.oracle import PaneTargetProvider
from robot_cleaner.policy.proposals import DeterministicProposalGate


@dataclass(frozen=True)
class PaneTargetResolution:
    """One model result, deterministic outcome, evidence record, and optional target."""

    authorization: ProposalAuthorization
    evaluation: PaneProposalEvaluationRecord
    target: PaneTarget | None


@dataclass(frozen=True)
class ModelBackedPaneTargetResolver:
    """Preserve M5 geometry authority while incrementally replacing target identity."""

    proposal_provider: PaneProposalProvider
    proposal_gate: DeterministicProposalGate
    geometry_provider: PaneTargetProvider

    def resolve(
        self,
        *,
        request: PaneProposalRequest,
        image: CameraFrame,
        evidence: ProposalSafetyEvidence,
        simulation_time_s: float,
    ) -> PaneTargetResolution:
        """Return geometry only after an accepted model proposal names the planned pane."""
        result = self.proposal_provider.propose(request, image)
        authorization = self.proposal_gate.authorize(
            result, request, evidence, simulation_time_s
        )
        evaluation = evaluate_pane_proposal(
            request=request,
            oracle_target=request.planned_target,
            result=result,
            authorization=authorization,
        )
        if authorization.outcome is not ProposalOutcome.EXECUTE:
            return PaneTargetResolution(
                authorization=authorization,
                evaluation=evaluation,
                target=None,
            )
        return PaneTargetResolution(
            authorization=authorization,
            evaluation=evaluation,
            target=self.geometry_provider.target_for(request.planned_target.pane_id),
        )
