"""Reproducible records comparing model pane proposals with scenario truth."""

from pydantic import BaseModel, ConfigDict, model_validator

from robot_cleaner.domain.proposals import (
    PaneCandidate,
    PaneProposalEnvelope,
    PaneProposalRequest,
    ProposalAuthorization,
    ProposalProviderFailure,
)
from robot_cleaner.models.protocol import PaneProposalResult


class PaneProposalEvaluationRecord(BaseModel):
    """One inspectable proposal/evidence outcome without raw image or credentials."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    request: PaneProposalRequest
    oracle_target: PaneCandidate
    proposal: PaneProposalEnvelope | None = None
    provider_failure: ProposalProviderFailure | None = None
    authorization: ProposalAuthorization
    target_matches_oracle: bool

    @model_validator(mode="after")
    def validate_result_shape(self) -> "PaneProposalEvaluationRecord":
        """Require exactly one recorded provider result shape."""
        if (self.proposal is None) == (self.provider_failure is None):
            raise ValueError("record exactly one proposal or provider failure")
        return self


def evaluate_pane_proposal(
    *,
    request: PaneProposalRequest,
    oracle_target: PaneCandidate,
    result: PaneProposalResult,
    authorization: ProposalAuthorization,
) -> PaneProposalEvaluationRecord:
    """Build a machine-readable record with a deterministic correctness label."""
    proposal = result if isinstance(result, PaneProposalEnvelope) else None
    failure = result if isinstance(result, ProposalProviderFailure) else None
    selected = proposal.content.candidate if proposal is not None else None
    return PaneProposalEvaluationRecord(
        request=request,
        oracle_target=oracle_target,
        proposal=proposal,
        provider_failure=failure,
        authorization=authorization,
        target_matches_oracle=selected == oracle_target,
    )
