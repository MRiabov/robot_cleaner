#!/usr/bin/env python3
"""Render one repeatable R5E articulation/load/contact measurement sequence."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict

from robot_cleaner.runtime.features.command_authorization.models.commands import (
    MastPositionActuatorCommand,
)
from robot_cleaner.runtime.features.command_authorization.models.results import (
    ActuatorCommandResultStatus,
)
from robot_cleaner.simulation.genesis import GenesisBackend
from robot_cleaner.simulation.genesis.runtime.safety_schedule import (
    GenesisExecutionProfile,
)
from robot_cleaner.simulation.hardware_definition.brush import BrushCapabilityMode
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastLoadCase,
)


class R5EReviewManifest(BaseModel):
    """Hash-bound measurement from one combined runtime robot."""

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

    def capture(simulator_backend: GenesisBackend, phase: str, view: str) -> None:
        path = output_dir / f"r5e-{phase}.png"
        # Genesis renders an RGB array, but the adapter publishes no types, so it
        # hands the frame over unannotated.
        rgb = cast(np.ndarray, simulator_backend.capture_review_frame(view))
        Image.fromarray(rgb).save(path)
        frame_hashes[path.name] = sha256(path.read_bytes()).hexdigest()
        observations[phase] = simulator_backend.observe().model_dump(mode="json")

    full_backend = GenesisBackend(
        seed=arguments.seed,
        execution_profile=GenesisExecutionProfile.PRODUCTION,
        brush_capability_mode=BrushCapabilityMode.VISUAL_ONLY,
        render_review_frames=True,
    )
    try:
        capture(full_backend, "00-overview", "overview")
        _require_mast(full_backend, sequence_id=1, elevation=0.30, extension=5.0)
        full_backend.step(1500)
        capture(full_backend, "01-full-reach", "full_reach")
        capture(full_backend, "02-mast-base", "mast_base")

        full_backend.set_elastic_mast_diagnostic_load(
            ElasticMastLoadCase(name="brush-hose-lateral-reference-v1")
        )
        full_backend.step(2500)
        capture(full_backend, "03-loaded", "full_reach")
        full_backend.set_elastic_mast_diagnostic_load(None)
        full_backend.step(2500)
        capture(full_backend, "04-load-recovered", "full_reach")
        full_faults = tuple(fault.code.value for fault in full_backend.faults)
        if full_faults:
            raise RuntimeError("R5E full-reach review produced a mechanics fault")
    finally:
        full_backend.close()

    contact_backend = GenesisBackend(
        seed=arguments.seed,
        execution_profile=GenesisExecutionProfile.PRODUCTION,
        brush_capability_mode=BrushCapabilityMode.SOFT_CONTACT,
        include_r4_contact_fixture=True,
        render_review_frames=True,
    )
    try:
        capture(contact_backend, "05-contact-rest", "contact")
        _require_mast(
            contact_backend,
            sequence_id=2,
            elevation=contact_backend.brush_parameters.contact_elevation_rad,
            extension=0.0,
        )
        contact_backend.step(250)
        capture(contact_backend, "06-contact-compressed", "contact")
        _require_mast(contact_backend, sequence_id=3, elevation=0.08, extension=0.0)
        contact_backend.step(500)
        capture(contact_backend, "07-contact-recovered", "contact")
        contact_faults = tuple(fault.code.value for fault in contact_backend.faults)
        manifest = R5EReviewManifest(
            seed=arguments.seed,
            timestep_s=contact_backend.time_step_s,
            elastic_revision=contact_backend.elastic_mast_revision,
            elastic_dof_count=contact_backend.elastic_mast_dof_count,
            brush_particle_count=contact_backend.brush_particle_count,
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
        contact_backend.close()


def _require_mast(
    simulator_backend: GenesisBackend,
    *,
    sequence_id: int,
    elevation: float,
    extension: float,
) -> None:
    result = simulator_backend.execute_mast(
        MastPositionActuatorCommand(
            sequence_id=sequence_id,
            issued_at_s=simulator_backend.clock.now_s,
            yaw_rad=0.0,
            elevation_rad=elevation,
            extension_m=extension,
        )
    )
    if result.status is not ActuatorCommandResultStatus.SUCCEEDED:
        raise RuntimeError(f"R5E review mast command failed: {result.failure_reason}")


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=41)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser


if __name__ == "__main__":
    main()
