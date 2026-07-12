"""Observable M9 proposal-provider, safety, replay, and evaluation behavior."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from sys import executable
from typing import cast

import pytest
from pydantic import SecretStr
from typer.testing import CliRunner

from robot_cleaner.cli import app
from robot_cleaner.domain.cleaning import MastTargetPose, PaneGeometry, PaneTarget
from robot_cleaner.domain.events import EventName
from robot_cleaner.domain.proposals import (
    NormalizedImageBox,
    PaneCandidate,
    PaneProposalEnvelope,
    PaneProposalRequest,
    PaneSelectionContent,
    PaneSelectionDecision,
    ProposalOutcome,
    ProposalProviderFailure,
    ProposalRejectionReason,
    ProposalSafetyEvidence,
    ProviderFailureReason,
)
from robot_cleaner.models.evaluation import evaluate_pane_proposal
from robot_cleaner.models.openrouter import (
    OpenRouterPaneProposalProvider,
    OpenRouterRequestError,
    OpenRouterSettings,
)
from robot_cleaner.models.protocol import CameraFrame
from robot_cleaner.models.replay import ReplayPaneProposalProvider
from robot_cleaner.models.stub import StubPaneProposalProvider
from robot_cleaner.models.worker import SubprocessPaneProposalProvider
from robot_cleaner.policy.model_integration import ModelBackedPaneTargetResolver
from robot_cleaner.policy.oracle import DeterministicOraclePaneProvider
from robot_cleaner.policy.proposals import DeterministicProposalGate
from robot_cleaner.simulation.scenarios.single_pane import (
    run_model_selected_single_pane_scenario,
)


def candidate() -> PaneCandidate:
    return PaneCandidate(pane_id="pane.front.upper", window_id="window.front.upper")


def request(now_s: float = 10.0) -> PaneProposalRequest:
    return PaneProposalRequest(
        request_id="proposal-001",
        job_id="job-001",
        simulation_time_s=now_s,
        source_observation_id="camera.elevated.frame-14",
        source_observed_at_s=now_s,
        planned_target=candidate(),
        candidates=(candidate(),),
    )


def proposal(
    *,
    confidence: float = 0.95,
    uncertainty: float = 0.05,
    selected: bool = True,
) -> PaneProposalEnvelope:
    content = PaneSelectionContent(
        decision=PaneSelectionDecision.SELECT
        if selected
        else PaneSelectionDecision.NO_DECISION,
        candidate=candidate() if selected else None,
        image_box=NormalizedImageBox(left=0.2, top=0.1, width=0.5, height=0.6)
        if selected
        else None,
        confidence=confidence,
        uncertainty=uncertainty,
    )
    return PaneProposalEnvelope(
        request_id="proposal-001",
        provider_id="test-provider",
        model_revision="test-model-v1",
        source_observed_at_s=10.0,
        content=content,
    )


def evidence(**updates: bool | float) -> ProposalSafetyEvidence:
    values: dict[str, bool | float] = {
        "visibility_observed_at_s": 10.0,
        "target_visible": True,
        "collision_observed_at_s": 10.0,
        "collision_free": True,
        "boundary_observed_at_s": 10.0,
        "within_boundary": True,
        "stability_observed_at_s": 10.0,
        "stability_safe": True,
    }
    values.update(updates)
    return ProposalSafetyEvidence.model_validate(values)


def test_valid_current_selection_executes_only_after_deterministic_evidence() -> None:
    authorization = DeterministicProposalGate().authorize(
        proposal(), request(), evidence(), simulation_time_s=10.1
    )

    assert authorization.outcome is ProposalOutcome.EXECUTE
    assert authorization.reasons == ()


@pytest.mark.parametrize(
    ("updates", "expected_reason"),
    [
        ({"target_visible": False}, ProposalRejectionReason.TARGET_NOT_VISIBLE),
        ({"collision_free": False}, ProposalRejectionReason.COLLISION_UNSAFE),
        ({"within_boundary": False}, ProposalRejectionReason.BOUNDARY_UNSAFE),
        ({"stability_safe": False}, ProposalRejectionReason.STABILITY_UNSAFE),
        (
            {"visibility_observed_at_s": 9.0},
            ProposalRejectionReason.VISIBILITY_STALE,
        ),
    ],
)
def test_unsafe_or_stale_evidence_stops_the_proposal(
    updates: dict[str, bool | float], expected_reason: ProposalRejectionReason
) -> None:
    authorization = DeterministicProposalGate().authorize(
        proposal(), request(), evidence(**updates), simulation_time_s=10.1
    )

    assert authorization.outcome is ProposalOutcome.STOP
    assert expected_reason in authorization.reasons


def test_uncertain_stale_or_context_mismatched_proposal_requests_intervention() -> None:
    gate = DeterministicProposalGate()

    low_confidence = gate.authorize(
        proposal(confidence=0.79), request(), evidence(), simulation_time_s=10.0
    )
    assert low_confidence.outcome is ProposalOutcome.REQUEST_INTERVENTION
    assert ProposalRejectionReason.LOW_CONFIDENCE in low_confidence.reasons

    stale = gate.authorize(proposal(), request(), evidence(), simulation_time_s=10.6)
    assert stale.outcome is ProposalOutcome.REQUEST_INTERVENTION
    assert ProposalRejectionReason.STALE_SOURCE_OBSERVATION in stale.reasons

    mismatched = proposal().model_copy(update={"request_id": "proposal-other"})
    context = gate.authorize(mismatched, request(), evidence(), simulation_time_s=10.0)
    assert context.outcome is ProposalOutcome.REQUEST_INTERVENTION
    assert context.reasons == (ProposalRejectionReason.REQUEST_MISMATCH,)


def test_provider_failure_enters_manual_fallback_and_evaluation_remains_safe() -> None:
    failure = ProposalProviderFailure(
        request_id="proposal-001",
        provider_id="openrouter",
        reason=ProviderFailureReason.UNAVAILABLE,
        retryable=True,
    )
    authorization = DeterministicProposalGate().authorize(
        failure, request(), evidence(), simulation_time_s=10.0
    )
    record = evaluate_pane_proposal(
        request=request(),
        oracle_target=candidate(),
        result=failure,
        authorization=authorization,
    )

    assert authorization.outcome is ProposalOutcome.MANUAL_FALLBACK
    assert record.provider_failure == failure
    assert record.target_matches_oracle is False
    assert "data" not in record.model_dump_json()


def test_replay_provider_is_deterministic_and_never_needs_image_interpretation() -> (
    None
):
    provider = ReplayPaneProposalProvider({"proposal-001": proposal()})

    result = provider.propose(
        request(), CameraFrame(media_type="image/png", data=b"fixture-image")
    )

    assert result == proposal()


def test_stub_provider_can_be_swapped_without_policy_or_gate_rewrites() -> None:
    provider = StubPaneProposalProvider(proposal().content)
    result = provider.propose(
        request(), CameraFrame(media_type="image/png", data=b"fixture-image")
    )

    assert isinstance(result, PaneProposalEnvelope)
    assert result.provider_id == "stub-worker"
    assert (
        DeterministicProposalGate()
        .authorize(result, request(), evidence(), simulation_time_s=10.0)
        .outcome
        is ProposalOutcome.EXECUTE
    )


def test_model_backed_resolver_uses_m5_geometry_only_after_authorization() -> None:
    target = PaneTarget(
        geometry=PaneGeometry(
            pane_id="pane.front.upper",
            frame_id="pane.front.upper.frame",
            width_m=1.2,
            height_m=1.0,
        ),
        cleaning_start_pose=MastTargetPose(
            yaw_rad=0.0, elevation_rad=0.8, extension_m=2.0
        ),
        retracted_pose=MastTargetPose(yaw_rad=0.0, elevation_rad=0.2, extension_m=0.0),
    )
    resolver = ModelBackedPaneTargetResolver(
        proposal_provider=StubPaneProposalProvider(proposal().content),
        proposal_gate=DeterministicProposalGate(),
        geometry_provider=DeterministicOraclePaneProvider(target),
    )

    resolution = resolver.resolve(
        request=request(),
        image=CameraFrame(media_type="image/png", data=b"fixture-image"),
        evidence=evidence(),
        simulation_time_s=10.0,
    )

    assert resolution.authorization.outcome is ProposalOutcome.EXECUTE
    assert resolution.target == target
    assert resolution.evaluation.target_matches_oracle


def test_subprocess_stub_worker_uses_jsonl_boundary_and_local_revalidation() -> None:
    provider = SubprocessPaneProposalProvider(
        (executable, "-m", "robot_cleaner.models.stub_worker")
    )

    result = provider.propose(
        request(), CameraFrame(media_type="image/png", data=b"fixture-image")
    )

    assert isinstance(result, PaneProposalEnvelope)
    assert result.provider_id == "stub-worker"
    assert result.content.candidate == candidate()


def test_model_selected_scenario_executes_m5_only_after_valid_proposal() -> None:
    scenario_target = PaneCandidate(
        pane_id="pane.front.upstairs.left", window_id="window.front.upstairs.left"
    )
    scenario_content = PaneSelectionContent(
        decision=PaneSelectionDecision.SELECT,
        candidate=scenario_target,
        image_box=NormalizedImageBox(left=0.2, top=0.1, width=0.5, height=0.6),
        confidence=0.95,
        uncertainty=0.05,
    )
    run = run_model_selected_single_pane_scenario(
        31, StubPaneProposalProvider(scenario_content)
    )

    assert run.manifest.autonomous_job_complete
    assert run.result is not None
    assert run.resolution.authorization.outcome is ProposalOutcome.EXECUTE
    assert EventName.MODEL_PROPOSAL_RECEIVED in {
        event.event_name for event in run.events
    }
    assert EventName.CLEANING_RESULT in {event.event_name for event in run.events}


def test_unavailable_provider_records_incomplete_autonomous_job_without_cleaning() -> (
    None
):
    run = run_model_selected_single_pane_scenario(31, ReplayPaneProposalProvider({}))

    assert not run.manifest.autonomous_job_complete
    assert run.result is None
    assert run.resolution.authorization.outcome is ProposalOutcome.MANUAL_FALLBACK
    names = {event.event_name for event in run.events}
    assert EventName.MODEL_PROVIDER_FAILURE in names
    assert EventName.CLEANING_RESULT not in names


def test_model_integration_demo_writes_replayable_worker_and_cleaning_evidence(
    tmp_path: Path,
) -> None:
    result = CliRunner().invoke(
        app,
        [
            "--logs-dir",
            str(tmp_path / "logs"),
            "model-integration-demo",
            "--seed",
            "31",
            "--output-dir",
            str(tmp_path / "artifacts"),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "autonomous_job_complete=True" in result.output
    manifest = tmp_path / "artifacts" / "model-proposal-manifest.json"
    evaluation = tmp_path / "artifacts" / "model-proposal-evaluation.json"
    events = tmp_path / "artifacts" / "model-proposal-events.jsonl"
    assert '"provider_id": "stub-worker"' in manifest.read_text(encoding="utf-8")
    assert '"target_matches_oracle": true' in evaluation.read_text(encoding="utf-8")
    assert '"model.proposal_decision"' in events.read_text(encoding="utf-8")


@dataclass
class FixtureTransport:
    """In-memory OpenRouter transport that records request structure only."""

    response: Mapping[str, object]
    calls: list[tuple[str, Mapping[str, str], Mapping[str, object], float]] = field(
        default_factory=list
    )

    def post_json(
        self,
        url: str,
        headers: Mapping[str, str],
        body: Mapping[str, object],
        timeout_s: float,
    ) -> Mapping[str, object]:
        self.calls.append((url, headers, body, timeout_s))
        return self.response


def settings() -> OpenRouterSettings:
    return OpenRouterSettings(
        api_key=SecretStr("test-key"),
        model="test/vision-model",
        api_base_url="https://provider.test",
    )


def openrouter_response(content: PaneSelectionContent) -> Mapping[str, object]:
    return {
        "id": "generation-001",
        "model": "test/vision-model:provider-a",
        "choices": [{"message": {"content": content.model_dump_json()}}],
    }


def test_openrouter_provider_sends_image_and_strict_schema_then_revalidates_response() -> (
    None
):
    transport = FixtureTransport(openrouter_response(proposal().content))
    provider = OpenRouterPaneProposalProvider(settings(), transport)

    result = provider.propose(
        request(), CameraFrame(media_type="image/png", data=b"fixture-image")
    )

    assert result == proposal().model_copy(
        update={
            "provider_id": "openrouter",
            "model_revision": "test/vision-model:provider-a",
            "debug_metadata": {"provider_response_id": "generation-001"},
        }
    )
    url, headers, body, timeout_s = transport.calls[0]
    assert url == "https://provider.test/api/v1/chat/completions"
    assert headers["Authorization"] == "Bearer test-key"
    assert timeout_s == 20.0
    assert body["provider"] == {"require_parameters": True}
    response_format = body["response_format"]
    assert isinstance(response_format, dict)
    assert response_format["type"] == "json_schema"
    messages_value = body["messages"]
    assert isinstance(messages_value, list)
    messages = cast(list[object], messages_value)
    assert isinstance(messages[1], dict)
    user_message = cast(dict[str, object], messages[1])
    content_value = user_message["content"]
    assert isinstance(content_value, list)
    content = cast(list[object], content_value)
    assert isinstance(content[1], dict)
    image_item = cast(dict[str, object], content[1])
    image_url_value = image_item["image_url"]
    assert isinstance(image_url_value, dict)
    image_url = cast(dict[str, object], image_url_value)
    image_value = image_url["url"]
    assert isinstance(image_value, str)
    image = image_value
    assert image.startswith("data:image/png;base64,")


def test_openrouter_invalid_schema_or_transport_failure_returns_typed_failure() -> None:
    invalid = FixtureTransport({"choices": [{"message": {"content": "{}"}}]})
    invalid_result = OpenRouterPaneProposalProvider(settings(), invalid).propose(
        request(), CameraFrame(media_type="image/jpeg", data=b"fixture-image")
    )
    assert isinstance(invalid_result, ProposalProviderFailure)
    assert invalid_result.reason is ProviderFailureReason.INVALID_RESPONSE

    error = OpenRouterRequestError("OpenRouter request timed out", retryable=True)

    @dataclass
    class FailingTransport:
        def post_json(
            self,
            url: str,
            headers: Mapping[str, str],
            body: Mapping[str, object],
            timeout_s: float,
        ) -> Mapping[str, object]:
            del url, headers, body, timeout_s
            raise error

    failed_result = OpenRouterPaneProposalProvider(
        settings(), FailingTransport()
    ).propose(request(), CameraFrame(media_type="image/jpeg", data=b"fixture-image"))
    assert isinstance(failed_result, ProposalProviderFailure)
    assert failed_result.reason is ProviderFailureReason.TIMEOUT
    assert failed_result.retryable
