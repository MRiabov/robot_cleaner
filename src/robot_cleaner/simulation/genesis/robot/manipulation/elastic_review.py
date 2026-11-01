"""Reproducible numeric and visual measurement for the R3E decision."""
# pyright: reportMissingTypeStubs=false, reportUnknownArgumentType=false

from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.genesis.robot.manipulation.elastic_evaluation import (
    ElasticMastEvaluation,
    GenesisElasticMastEvaluator,
    validate_load,
)
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastLoadCase,
    ElasticMastParameters,
)


class ElasticMastReviewManifest(BaseModel):
    """Hash-bound R3E result at the file edge."""

    model_config = ConfigDict(frozen=True)

    schema_revision: str = "m3-r3e-review-v1"
    parameters_revision: str
    genesis_revision: str = "1.2.2"
    representation: str = (
        "0.25 m nominal segments (6 contracted, 16 intermediate, 26 full), "
        "two-axis passive reduced rigid beam"
    )
    elastic_measurement_source: str = (
        "gravity and generalized loads through passive Genesis springs/dampers; "
        "no elastic coordinate assignment"
    )
    parameters: dict[str, object]
    evaluations: dict[str, dict[str, object]]
    rejected_load: dict[str, str]
    candidate_comparison: dict[str, str]
    frames: tuple[str, ...]
    frame_sha256: dict[str, str]
    visual_review_status: str = "PENDING_VISUAL_INSPECTION"
    case_set_numeric_acceptance_pass: bool


def _evaluation_result(result: ElasticMastEvaluation) -> dict[str, object]:
    return {
        "accepted": result.accepted,
        "extension_m": result.extension_m,
        "lateral_load_n": result.lateral_load_n,
        "load_case_name": result.load_case_name,
        "distributed_hose_load_n_m": result.distributed_hose_load_n_m,
        "analytical_lateral_deflection_m": result.analytical_lateral_deflection_m,
        "undeformed_head_position_m": result.undeformed_head_position_m,
        "gravity_deflection_m": result.gravity_deflection_m,
        "gravity": result.gravity.model_dump(mode="json"),
        "loaded": result.loaded.model_dump(mode="json"),
        "recovered": result.recovered.model_dump(mode="json"),
        "faults": [fault.model_dump(mode="json") for fault in result.faults],
        "elastic_dof_count": result.elastic_dof_count,
        "collision_geometry_count": result.collision_geometry_count,
    }


def render_elastic_mast_review(
    output_dir: Path, *, parameters: ElasticMastParameters | None = None
) -> Path:
    """Run contracted/intermediate/full cases and render the full-reach sequence."""
    selected = parameters or ElasticMastParameters()
    output_dir.mkdir(parents=True, exist_ok=True)
    frame_names: list[str] = []
    frame_hashes: dict[str, str] = {}

    def save_frame(phase: str, rgb: object) -> None:
        path = output_dir / f"full-{phase}.png"
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(path)
        frame_names.append(path.name)
        frame_hashes[path.name] = sha256(path.read_bytes()).hexdigest()

    evaluations: dict[str, dict[str, object]] = {}
    load_case = ElasticMastLoadCase(name="brush-hose-lateral-reference-v1")
    for name, extension in (("contracted", 0.0), ("intermediate", 2.5)):
        result = GenesisElasticMastEvaluator(selected).evaluate(
            extension_m=extension, load_case=load_case
        )
        evaluations[name] = _evaluation_result(result)
    full = GenesisElasticMastEvaluator(selected, frame_writer=save_frame).evaluate(
        extension_m=selected.maximum_extension_m, load_case=load_case
    )
    evaluations["full"] = _evaluation_result(full)
    rejected = validate_load(selected, (0.0, selected.maximum_validated_load_n + 0.01))
    assert rejected is not None
    manifest = ElasticMastReviewManifest(
        parameters_revision=selected.revision,
        parameters=asdict(selected),
        evaluations=evaluations,
        rejected_load={"code": rejected.code.value, "detail": rejected.detail},
        candidate_comparison={
            "one_dimensional_beam": (
                "retained as an independent stepped Euler-Bernoulli oracle reference policy; it has no "
                "standalone 3D collision body or rigid-head attachment"
            ),
            "reduced_rigid_beam": (
                "selected: 52 passive Genesis bending DOFs, 27 collision geometries, "
                "and bounded CPU load/release execution"
            ),
            "genesis_native_fem": (
                "rejected for P0: 435 tetrahedra required more than 90 s for 3 s of "
                "CPU settling, and Genesis 1.2.2 cannot tetrahedralize a cylinder"
            ),
        },
        frames=tuple(frame_names),
        frame_sha256=frame_hashes,
        case_set_numeric_acceptance_pass=all(
            bool(entry["accepted"]) for entry in evaluations.values()
        ),
    )
    path = output_dir / "manifest.json"
    path.write_text(manifest.model_dump_json(indent=2) + "\n")
    return path
