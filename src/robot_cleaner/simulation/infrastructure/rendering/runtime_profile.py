"""Simulator-neutral render-profile vocabulary."""

from enum import StrEnum


class RuntimeRenderProfile(StrEnum):
    """Versioned renderer consumers with distinct deterministic cost points."""

    DEVELOPMENT = "development"
    CI_FAST = "ci_fast"
    REVIEW = "review"
    PERCEPTION_EVAL = "perception_eval"
