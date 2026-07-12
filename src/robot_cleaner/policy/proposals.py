"""Deterministic authorization of bounded model proposals."""

from dataclasses import dataclass, field

from robot_cleaner.domain.proposals import (
    PaneProposalEnvelope,
    PaneProposalRequest,
    ProposalAuthorization,
    ProposalOutcome,
    ProposalProviderFailure,
    ProposalRejectionReason,
    ProposalSafetyConfig,
    ProposalSafetyEvidence,
)
from robot_cleaner.models.protocol import PaneProposalResult


@dataclass(frozen=True)
class DeterministicProposalGate:
    """Fail-closed gate that retains all execution authority outside the provider."""

    config: ProposalSafetyConfig = field(default_factory=ProposalSafetyConfig)

    def authorize(
        self,
        result: PaneProposalResult,
        request: PaneProposalRequest,
        evidence: ProposalSafetyEvidence,
        simulation_time_s: float,
    ) -> ProposalAuthorization:
        """Choose the sole safe outcome for one response and current evidence."""
        if isinstance(result, ProposalProviderFailure):
            return ProposalAuthorization(
                outcome=ProposalOutcome.MANUAL_FALLBACK,
                reasons=(ProposalRejectionReason.PROVIDER_FAILURE,),
            )
        if not self._request_matches(result, request):
            return _intervention(ProposalRejectionReason.REQUEST_MISMATCH)

        proposal_reasons = self._proposal_reasons(result, request, simulation_time_s)
        if proposal_reasons:
            return ProposalAuthorization(
                outcome=ProposalOutcome.REQUEST_INTERVENTION,
                reasons=tuple(proposal_reasons),
            )
        if result.content.candidate is None:
            return _intervention(ProposalRejectionReason.NO_TARGET_SELECTED)
        if (
            result.content.candidate not in request.candidates
            or result.content.candidate != request.planned_target
        ):
            return _intervention(ProposalRejectionReason.JOB_CONTEXT_MISMATCH)

        evidence_reasons = self._evidence_reasons(evidence, simulation_time_s)
        if evidence_reasons:
            return ProposalAuthorization(
                outcome=ProposalOutcome.STOP,
                reasons=tuple(evidence_reasons),
            )
        return ProposalAuthorization(outcome=ProposalOutcome.EXECUTE)

    def _request_matches(
        self, result: PaneProposalEnvelope, request: PaneProposalRequest
    ) -> bool:
        return (
            result.request_id == request.request_id
            and result.source_observed_at_s == request.source_observed_at_s
        )

    def _proposal_reasons(
        self,
        result: PaneProposalEnvelope,
        request: PaneProposalRequest,
        simulation_time_s: float,
    ) -> list[ProposalRejectionReason]:
        reasons: list[ProposalRejectionReason] = []
        age_s = simulation_time_s - request.source_observed_at_s
        if age_s < 0.0:
            reasons.append(ProposalRejectionReason.FUTURE_SOURCE_OBSERVATION)
        elif age_s > self.config.maximum_source_age_s:
            reasons.append(ProposalRejectionReason.STALE_SOURCE_OBSERVATION)
        if result.content.confidence < self.config.minimum_confidence:
            reasons.append(ProposalRejectionReason.LOW_CONFIDENCE)
        if result.content.uncertainty > self.config.maximum_uncertainty:
            reasons.append(ProposalRejectionReason.EXCESSIVE_UNCERTAINTY)
        return reasons

    def _evidence_reasons(
        self, evidence: ProposalSafetyEvidence, simulation_time_s: float
    ) -> list[ProposalRejectionReason]:
        reasons: list[ProposalRejectionReason] = []
        if _stale_or_future(
            simulation_time_s,
            evidence.visibility_observed_at_s,
            self.config.maximum_evidence_age_s,
        ):
            reasons.append(ProposalRejectionReason.VISIBILITY_STALE)
        elif not evidence.target_visible:
            reasons.append(ProposalRejectionReason.TARGET_NOT_VISIBLE)
        if _stale_or_future(
            simulation_time_s,
            evidence.collision_observed_at_s,
            self.config.maximum_evidence_age_s,
        ):
            reasons.append(ProposalRejectionReason.COLLISION_EVIDENCE_STALE)
        elif not evidence.collision_free:
            reasons.append(ProposalRejectionReason.COLLISION_UNSAFE)
        if _stale_or_future(
            simulation_time_s,
            evidence.boundary_observed_at_s,
            self.config.maximum_evidence_age_s,
        ):
            reasons.append(ProposalRejectionReason.BOUNDARY_EVIDENCE_STALE)
        elif not evidence.within_boundary:
            reasons.append(ProposalRejectionReason.BOUNDARY_UNSAFE)
        if _stale_or_future(
            simulation_time_s,
            evidence.stability_observed_at_s,
            self.config.maximum_evidence_age_s,
        ):
            reasons.append(ProposalRejectionReason.STABILITY_EVIDENCE_STALE)
        elif not evidence.stability_safe:
            reasons.append(ProposalRejectionReason.STABILITY_UNSAFE)
        return reasons


def _intervention(reason: ProposalRejectionReason) -> ProposalAuthorization:
    return ProposalAuthorization(
        outcome=ProposalOutcome.REQUEST_INTERVENTION,
        reasons=(reason,),
    )


def _stale_or_future(now_s: float, observed_at_s: float, maximum_age_s: float) -> bool:
    age_s = now_s - observed_at_s
    return age_s < 0.0 or age_s > maximum_age_s
