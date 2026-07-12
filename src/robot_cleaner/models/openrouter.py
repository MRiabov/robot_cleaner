"""OpenRouter adapter for schema-constrained, image-backed pane proposals."""

import base64
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from socket import timeout as SocketTimeout
from typing import Protocol, Self, cast
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from robot_cleaner.domain.proposals import (
    PaneProposalEnvelope,
    PaneProposalRequest,
    PaneSelectionContent,
    ProposalProviderFailure,
    ProviderFailureReason,
)
from robot_cleaner.models.protocol import CameraFrame, PaneProposalResult
from robot_cleaner.telemetry.logger import logger

_CHAT_COMPLETIONS_PATH = "/api/v1/chat/completions"
_PROVIDER_ID = "openrouter"


class OpenRouterSettings(BaseSettings):
    """Untracked configuration required to call a selected OpenRouter model."""

    model_config = SettingsConfigDict(
        env_prefix="OPENROUTER_", env_file=".env", extra="ignore"
    )

    api_key: SecretStr
    model: str
    api_base_url: str = "https://openrouter.ai"
    timeout_s: float = 20.0
    app_title: str = "robot-cleaner"
    site_url: str | None = None

    @classmethod
    def from_environment(cls) -> Self:
        """Load required secrets only when an actual provider call is requested."""
        return cls()  # pyright: ignore[reportCallIssue]


class OpenRouterRequestError(RuntimeError):
    """Transport-level failure with a safe retry classification."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


class OpenRouterTransport(Protocol):
    """Small injectable transport that keeps OpenRouter tests credential-free."""

    def post_json(
        self,
        url: str,
        headers: Mapping[str, str],
        body: Mapping[str, object],
        timeout_s: float,
    ) -> Mapping[str, object]:
        """POST one JSON request and return the decoded JSON object."""
        ...


@dataclass(frozen=True)
class UrlLibOpenRouterTransport:
    """Standard-library HTTP transport; no competing client dependency is needed."""

    def post_json(
        self,
        url: str,
        headers: Mapping[str, str],
        body: Mapping[str, object],
        timeout_s: float,
    ) -> Mapping[str, object]:
        """Issue a bounded non-streaming request without logging sensitive content."""
        encoded = json.dumps(body).encode("utf-8")
        request = Request(url, data=encoded, headers=dict(headers), method="POST")
        try:
            with urlopen(request, timeout=timeout_s) as response:  # noqa: S310
                decoded = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raise OpenRouterRequestError(
                f"OpenRouter returned HTTP {error.code}",
                retryable=error.code >= 500 or error.code == 429,
            ) from error
        except (SocketTimeout, TimeoutError):
            raise OpenRouterRequestError(
                "OpenRouter request timed out", retryable=True
            ) from None
        except URLError as error:
            raise OpenRouterRequestError(
                "OpenRouter request could not reach the provider",
                retryable=True,
            ) from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise OpenRouterRequestError(
                "OpenRouter returned invalid JSON", retryable=False
            ) from error
        if not isinstance(decoded, dict):
            raise OpenRouterRequestError(
                "OpenRouter response must be a JSON object", retryable=False
            )
        return cast(Mapping[str, object], decoded)


@dataclass(frozen=True)
class OpenRouterPaneProposalProvider:
    """Request a bounded pane selection; never create a runtime command."""

    settings: OpenRouterSettings
    transport: OpenRouterTransport = field(default_factory=UrlLibOpenRouterTransport)

    def propose(
        self, request: PaneProposalRequest, image: CameraFrame
    ) -> PaneProposalResult:
        """Call OpenRouter and locally validate the returned strict-schema content."""
        try:
            response = self.transport.post_json(
                self._url(),
                self._headers(),
                self._request_body(request, image),
                self.settings.timeout_s,
            )
            content = PaneSelectionContent.model_validate_json(
                _response_content(response)
            )
        except OpenRouterRequestError as error:
            logger.warning(
                "model.openrouter_request_failed",
                request_id=request.request_id,
                model=self.settings.model,
                retryable=error.retryable,
            )
            return ProposalProviderFailure(
                request_id=request.request_id,
                provider_id=_PROVIDER_ID,
                reason=ProviderFailureReason.TIMEOUT
                if "timed out" in str(error)
                else ProviderFailureReason.UNAVAILABLE,
                retryable=error.retryable,
                detail=str(error),
            )
        except (KeyError, TypeError, ValidationError, ValueError):
            logger.warning(
                "model.openrouter_response_invalid",
                request_id=request.request_id,
                model=self.settings.model,
            )
            return ProposalProviderFailure(
                request_id=request.request_id,
                provider_id=_PROVIDER_ID,
                reason=ProviderFailureReason.INVALID_RESPONSE,
                retryable=False,
                detail="OpenRouter response did not match pane-selection schema",
            )
        return PaneProposalEnvelope(
            request_id=request.request_id,
            provider_id=_PROVIDER_ID,
            model_revision=_response_model(response, self.settings.model),
            source_observed_at_s=request.source_observed_at_s,
            content=content,
            debug_metadata=_debug_metadata(response),
        )

    def _url(self) -> str:
        return f"{self.settings.api_base_url.rstrip('/')}{_CHAT_COMPLETIONS_PATH}"

    def _headers(self) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.settings.api_key.get_secret_value()}",
            "Content-Type": "application/json",
            "X-OpenRouter-Title": self.settings.app_title,
        }
        if self.settings.site_url is not None:
            headers["HTTP-Referer"] = self.settings.site_url
        return headers

    def _request_body(
        self, request: PaneProposalRequest, image: CameraFrame
    ) -> dict[str, object]:
        candidates = [
            candidate.model_dump(mode="json") for candidate in request.candidates
        ]
        prompt = (
            "Select at most one target pane from the supplied candidate list. "
            "Return NO_DECISION whenever the image cannot support a confident selection. "
            "You only propose a pane and normalized image box; you never authorize "
            "motion, water, stabilizers, or an actuator command. "
            f"Job ID: {request.job_id}. Candidate panes: {json.dumps(candidates)}."
        )
        schema = PaneSelectionContent.model_json_schema()
        return {
            "model": self.settings.model,
            "stream": False,
            "temperature": 0.0,
            "messages": [
                {
                    "role": "system",
                    "content": "Return only the requested JSON-schema object.",
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": _image_data_url(image)},
                        },
                    ],
                },
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "pane_selection",
                    "strict": True,
                    "schema": schema,
                },
            },
            "provider": {"require_parameters": True},
        }


def _image_data_url(image: CameraFrame) -> str:
    encoded = base64.b64encode(image.data).decode("ascii")
    return f"data:{image.media_type};base64,{encoded}"


def _response_content(response: Mapping[str, object]) -> str:
    choices_value = response["choices"]
    if not isinstance(choices_value, list) or not choices_value:
        raise ValueError("OpenRouter response requires at least one choice")
    choices = cast(list[object], choices_value)
    choice_value = choices[0]
    if not isinstance(choice_value, Mapping):
        raise TypeError("OpenRouter choice must be an object")
    choice = cast(Mapping[str, object], choice_value)
    message_value = choice.get("message")
    if not isinstance(message_value, Mapping):
        raise TypeError("OpenRouter choice requires a message")
    message = cast(Mapping[str, object], message_value)
    content_value = message.get("content")
    if not isinstance(content_value, str):
        raise TypeError("OpenRouter message content must be a string")
    return content_value


def _response_model(response: Mapping[str, object], configured_model: str) -> str:
    model = response.get("model")
    return model if isinstance(model, str) and model else configured_model


def _debug_metadata(response: Mapping[str, object]) -> dict[str, str]:
    response_id = response.get("id")
    if not isinstance(response_id, str):
        return {}
    return {"provider_response_id": response_id}
