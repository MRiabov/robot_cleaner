#!/usr/bin/env python3
"""Generate outcome-independent ENV-011 seed reservations."""

from __future__ import annotations

from argparse import ArgumentParser
from hashlib import sha256
from json import dumps
from pathlib import Path

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedCatalog,
    SeedEntry,
    SeedPlan,
    SeedReservation,
)
from robot_cleaner.evaluation.infrastructure.corpus.corpus_analysis import (
    analyze_scene,
    audit_oracle_truth,
    audit_seed_catalog,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    ENV_012_JOB_CONDITION_QUOTA_MINIMA,
    scene_manifest_digest,
    structural_diversity_signature,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
)


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument(
        "--plan",
        type=Path,
        default=Path("config/procedural-environments/m8-seed-plan-v1.json"),
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    options = parser.parse_args(arguments)
    plan = SeedPlan.model_validate_json(options.plan.read_text(encoding="utf-8"))
    generator = ResidentialSceneGenerator()
    reservations = []
    failures: list[dict[str, object]] = []
    for block in plan.blocks:
        entries = []
        for ordinal in range(block.count):
            seed = block.seed_start + ordinal
            profile_id = block.profile_ids[ordinal % len(block.profile_ids)]
            entry_id = f"{plan.plan_revision}:{block.split.value}:{ordinal}:{profile_id}:{seed}"
            try:
                scene = generator.generate(seed, profile_id)
                validation = SceneValidator().validate(scene)
                audit = audit_oracle_truth(entry_id, scene)
                if not validation.valid or not audit.complete:
                    raise ValueError(
                        "SEED_SCENE_INELIGIBLE:"
                        + ",".join(
                            (
                                *[item.value for item in validation.reasons],
                                *audit.failures,
                            )
                        )
                    )
                relative_path = (
                    Path("populations")
                    / block.split.value.lower()
                    / f"{ordinal:04d}.json"
                )
                target = options.output_dir / relative_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(
                    scene.model_dump_json(indent=2) + "\n", encoding="utf-8"
                )
                analysis = analyze_scene(entry_id, scene)
                job_condition_quotas = tuple(
                    sorted(
                        {
                            bucket.removeprefix("job_condition_quota:")
                            for bucket in analysis.bucket_ids
                            if bucket.startswith("job_condition_quota:")
                        }
                        | (
                            {"soiling:CLEAN_CONTROL"}
                            if not scene.pane_soiling
                            else set()
                        )
                    )
                )
                soiling = tuple(
                    sorted(
                        bucket
                        for bucket in analysis.bucket_ids
                        if bucket.startswith("soiling")
                        and bucket != "soiling:CLEAN_CONTROL"
                    )
                )
                entries.append(
                    SeedEntry(
                        entry_id=entry_id,
                        source_revision=scene.generator_revision,
                        artifact_reference_digest=sha256(
                            target.read_bytes()
                        ).hexdigest(),
                        manifest_relative_path=relative_path.as_posix(),
                        scene_manifest_digest=scene_manifest_digest(scene),
                        structural_fingerprint_revision=(
                            structural_diversity_signature(scene).revision
                        ),
                        structural_fingerprint=(
                            structural_diversity_signature(scene).digest
                        ),
                        job_specification_digest=audit.oracle_truth_digest,
                        job_completion_eligible=True,
                        mandatory_job_condition_quotas=job_condition_quotas,
                        abnormal_soiling_job_condition_quotas=soiling,
                    )
                )
            except Exception as error:  # noqa: BLE001 - retain planned failures
                failures.append(
                    {
                        "entry_id": entry_id,
                        "split": block.split.value,
                        "seed": seed,
                        "profile_id": profile_id,
                        "reason": f"{type(error).__name__}:{error}",
                    }
                )
        if entries:
            reservations.append(
                SeedReservation(
                    reservation_id=f"{plan.plan_revision}:{block.split.value}",
                    split=block.split,
                    entries=tuple(entries),
                )
            )
    options.output_dir.mkdir(parents=True, exist_ok=True)
    (options.output_dir / "m8-seed-failures.json").write_text(
        dumps(failures, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if failures or len(reservations) != len(plan.blocks):
        return 1
    catalog = SeedCatalog(
        catalog_revision=plan.plan_revision, reservations=tuple(reservations)
    )
    audit = audit_seed_catalog(
        catalog,
        tuple(ENV_012_JOB_CONDITION_QUOTA_MINIMA),
        scene_artifacts_root=options.output_dir,
    )
    (options.output_dir / "m8-seed-catalog.json").write_text(
        catalog.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (options.output_dir / "m8-seed-audit.json").write_text(
        audit.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return 0 if audit.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
