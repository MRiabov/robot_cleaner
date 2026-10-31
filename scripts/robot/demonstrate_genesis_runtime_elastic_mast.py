#!/usr/bin/env python3
"""Render one reproducible R5E articulation/load/contact evidence sequence."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    MastPositionCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    CommandResultStatus,
)
from robot_cleaner.simulation.genesis import GenesisEnvironment
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.hardware_definition.brush import BrushCapabilityMode
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastLoadCase,
)


class R5EReviewManifest(BaseModel):
    """Hash-bound evidence from one combined runtime robot."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: str = "m3-r5e-review-v1"
    seed: int
    timestep_s: float
    elastic_revision: str
    elastic_dof_count: int
    brush_particle_count: int
    self_collision_disabled: bool
    observations: dict[str, dict[str, Any]]
    frame_sha256: dict[str, str]
    faults: tuple[str, ...]


def main() -> None:
    arguments = _parser().parse_args()
    output_dir = arguments.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    observations: dict[str, dict[str, Any]] = {}
    frame_hashes: dict[str, str] = {}

    def capture(environment: GenesisEnvironment, phase: str, view: str) -> None:
        path = output_dir / f"r5e-{phase}.png"
        # Genesis renders an RGB array, but the adapter publishes no types, so it
        # hands the frame over unannotated.
        rgb = cast(np.ndarray, environment.capture_review_frame(view))
        Image.fromarray(rgb).save(path)
        frame_hashes[path.name] = sha256(path.read_bytes()).hexdigest()
        observations[phase] = environment.observe().model_dump(mode="json")

    full_environment = GenesisEnvironment(
        seed=arguments.seed,
        execution_profile=GenesisExecutionProfile.PRODUCTION,
        brush_capability_mode=BrushCapabilityMode.VISUAL_ONLY,
        render_review_frames=True,
    )
    try:
        capture(full_environment, "00-overview", "overview")
        _require_mast(full_environment, sequence_id=1, elevation=0.30, extension=5.0)
        full_environment.step(1500)
        capture(full_environment, "01-full-reach", "full_reach")
        capture(full_environment, "02-mast-base", "mast_base")

        full_environment.set_elastic_mast_diagnostic_load(
            ElasticMastLoadCase(name="brush-hose-lateral-reference-v1")
        )
        full_environment.step(2500)
        capture(full_environment, "03-loaded", "full_reach")
        full_environment.set_elastic_mast_diagnostic_load(None)
        full_environment.step(2500)
        capture(full_environment, "04-load-recovered", "full_reach")
        full_faults = tuple(fault.code.value for fault in full_environment.faults)
        if full_faults:
            raise RuntimeError("R5E full-reach review produced a mechanics fault")
    finally:
        full_environment.close()

    contact_environment = GenesisEnvironment(
        seed=arguments.seed,
        execution_profile=GenesisExecutionProfile.PRODUCTION,
        brush_capability_mode=BrushCapabilityMode.SOFT_CONTACT,
        include_r4_contact_fixture=True,
        render_review_frames=True,
    )
    try:
        capture(contact_environment, "05-contact-rest", "contact")
        _require_mast(
            contact_environment,
            sequence_id=2,
            elevation=contact_environment.brush_parameters.contact_elevation_rad,
            extension=0.0,
        )
        contact_environment.step(250)
        capture(contact_environment, "06-contact-compressed", "contact")
        _require_mast(contact_environment, sequence_id=3, elevation=0.08, extension=0.0)
        contact_environment.step(500)
        capture(contact_environment, "07-contact-recovered", "contact")
        contact_faults = tuple(fault.code.value for fault in contact_environment.faults)
        manifest = R5EReviewManifest(
            seed=arguments.seed,
            timestep_s=contact_environment.time_step_s,
            elastic_revision=contact_environment.elastic_mast_revision,
            elastic_dof_count=contact_environment.elastic_mast_dof_count,
            brush_particle_count=contact_environment.brush_particle_count,
            self_collision_disabled=True,
            observations=observations,
            frame_sha256=frame_hashes,
            faults=(*full_faults, *contact_faults),
        )
        (output_dir / "r5e-review-manifest.json").write_text(
            manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        if contact_faults:
            raise RuntimeError("R5E contact review produced a mechanics fault")
    finally:
        contact_environment.close()


def _require_mast(
    environment: GenesisEnvironment,
    *,
    sequence_id: int,
    elevation: float,
    extension: float,
) -> None:
    result = environment.execute_mast(
        MastPositionCommand(
            sequence_id=sequence_id,
            issued_at_s=environment.clock.now_s,
            yaw_rad=0.0,
            elevation_rad=elevation,
            extension_m=extension,
        )
    )
    if result.status is not CommandResultStatus.SUCCEEDED:
        raise RuntimeError(f"R5E review mast command failed: {result.failure_reason}")


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=41)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser


if __name__ == "__main__":
    main()
