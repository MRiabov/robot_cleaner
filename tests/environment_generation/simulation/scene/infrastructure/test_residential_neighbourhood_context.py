"""M8 O9 external street and neighbourhood context acceptance."""

from __future__ import annotations

import pytest

from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (
    FIXED_PROFILES,
)
from robot_cleaner.simulation.scene.infrastructure.topology import StreetContextVariant
from robot_cleaner.simulation.scene.infrastructure.validation.models import (
    SceneValidationReason,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
)
from robot_cleaner.simulation.scene.models import InteractionRole, SceneObjectType

_STREET_PROFILES: tuple[tuple[str, StreetContextVariant, str], ...] = (
    ("dublin-street-close", StreetContextVariant.DUBLIN_CLOSE, "context.close-end"),
    (
        "dublin-bus-corridor",
        StreetContextVariant.DUBLIN_DISTRIBUTOR,
        "context.road-marking.",
    ),
    (
        "dublin-inner-urban-terrace",
        StreetContextVariant.DUBLIN_INNER_URBAN,
        "context.overhead-wire.",
    ),
    (
        "dublin-public-green-edge",
        StreetContextVariant.DUBLIN_GREEN_EDGE,
        "context.public-green",
    ),
    (
        "tralee-estate-court",
        StreetContextVariant.TRALEE_ESTATE_COURT,
        "context.traffic-calming.table",
    ),
    (
        "tralee-curved-green-edge",
        StreetContextVariant.TRALEE_GREEN_EDGE,
        "context.road-extension.",
    ),
    (
        "tralee-bungalow-estate",
        StreetContextVariant.TRALEE_BUNGALOW_ESTATE,
        "context.traffic-calming.table",
    ),
    (
        "tralee-mature-tree-avenue",
        StreetContextVariant.TRALEE_TREE_AVENUE,
        "context.street-tree.6.",
    ),
)


def test_street_reference_profiles_cover_each_reviewed_context_variant() -> None:
    profiles = tuple(profile for profile in FIXED_PROFILES if profile.street_context)

    assert {profile.street_context for profile in profiles} == set(StreetContextVariant)
    assert {profile.profile_id for profile in profiles} == {
        profile_id for profile_id, _, _ in _STREET_PROFILES
    }
    assert all(profile.source_reference is not None for profile in profiles)


@pytest.mark.parametrize(("profile_id", "variant", "feature_prefix"), _STREET_PROFILES)
def test_reviewed_street_profiles_build_bounded_kinematic_context(
    profile_id: str,
    variant: StreetContextVariant,
    feature_prefix: str,
) -> None:
    scene = ResidentialSceneGenerator().generate(811, profile_id)
    context = tuple(item for item in scene.objects if "street-context" in item.tags)

    assert f"street_context:{variant.value}" in scene.generation_decisions
    assert f"street-context:{variant.value}" in scene.feature_tags
    assert context
    assert len(context) <= 2500
    assert all(
        item.interaction_role is InteractionRole.KINEMATIC_VISUAL for item in context
    )
    assert all(item.owner in {"neighbour", "public"} for item in context)
    assert all(item.scene_object_type is not SceneObjectType.PANE for item in context)
    assert any(item.semantic_id.startswith(feature_prefix) for item in context)
    property_roots = tuple(
        item
        for item in context
        if item.semantic_id.endswith(".house.main")
        and item.scene_object_type is SceneObjectType.NEIGHBOUR_HOUSE
    )
    expected_property_count = 10 if "public-green" in scene.feature_tags else 20
    assert len(property_roots) == expected_property_count
    assert "street_context_property_owner_row_left:5" in scene.generation_decisions
    assert "street_context_property_owner_row_right:5" in scene.generation_decisions
    assert any(item.semantic_id.startswith("context.street.west.") for item in context)
    assert any(item.semantic_id.startswith("context.street.east.") for item in context)
    assert any("simplified-lot-lod" in item.tags for item in context)
    canonical_decisions = tuple(
        decision
        for decision in scene.generation_decisions
        if decision.startswith("street_context_property:")
        and decision.endswith("canonical_height=True")
    )
    assert len(canonical_decisions) == expected_property_count * 4 // 5


def test_seeded_context_properties_are_not_translated_house_copies() -> None:
    scene = ResidentialSceneGenerator().generate(811, "dublin-street-close")
    roots = tuple(
        item
        for item in scene.objects
        if item.semantic_id.endswith(".house.main")
        and "seeded-context-property" in item.tags
    )
    forms = {
        tag for item in roots for tag in item.tags if tag.startswith("house-form:")
    }
    dimensions = {
        (round(item.geometry.size_x_m, 3), round(item.geometry.size_y_m, 3))
        for item in roots
    }
    child_seeds = {
        decision.rsplit("=", 1)[-1]
        for decision in scene.generation_decisions
        if decision.startswith("street_context_property:") and ":seed=" in decision
    }

    assert len(roots) == 20
    assert len(forms) >= 2
    assert len(dimensions) >= 3
    assert len(child_seeds) == len(roots)


def test_context_lod_has_complete_primary_shells_without_adjoining_fragments() -> None:
    scene = ResidentialSceneGenerator().generate(811, "dublin-street-close")
    context = tuple(item for item in scene.objects if "street-context" in item.tags)

    assert not any(".house.adjoining." in item.semantic_id for item in context)
    assert any(
        item.scene_object_type is SceneObjectType.WINDOW_FRAME for item in context
    )
    assert any(
        item.scene_object_type is SceneObjectType.WINDOW_SILL for item in context
    )
    for side in ("west", "east"):
        prefix = f"context.property.neighbour-row.{side}.1"
        wall = next(
            item
            for item in context
            if item.semantic_id == f"{prefix}.exterior-wall-lod"
        )
        glazing = tuple(
            item
            for item in context
            if item.semantic_id.startswith(prefix) and "non-target-glazing" in item.tags
        )
        assert glazing
        assert all(
            wall.geometry.world_frame_bounds.minimum.x_m
            <= item.geometry.center_x_m
            <= wall.geometry.world_frame_bounds.maximum.x_m
            for item in glazing
        )


def test_nearest_context_houses_sit_just_outside_the_active_lot() -> None:
    """The nearest house is adjacent, whatever the sampled lot width.

    A wider lot puts the neighbouring house farther from the active house's
    centre.  That is the lot constraint doing its job, not a generation gap,
    so assert the real invariant: the house is just outside the lot edge and
    the centre distance follows the lot instead of a fixed 14.5 m cap.
    """
    generator = ResidentialSceneGenerator()
    # Four seeds cover both sides and the sampled lot-width range without
    # exceeding the tier's per-test timeout.
    for seed in (0, 5, 22, 24):
        scene = generator.generate(seed, "dublin-street-close")
        by_id = {item.semantic_id: item for item in scene.objects}
        active = by_id["house.main"].geometry
        west = by_id["context.property.neighbour-row.west.1.house.main"].geometry
        east = by_id["context.property.neighbour-row.east.1.house.main"].geometry
        lot_x = tuple(vertex.x_m for vertex in scene.active_lot.vertices)
        west_gap_m = min(lot_x) - (west.center_x_m + west.size_x_m / 2.0)
        east_gap_m = (east.center_x_m - east.size_x_m / 2.0) - max(lot_x)
        assert -1.0e-6 <= west_gap_m <= 1.5
        assert -1.0e-6 <= east_gap_m <= 1.5
        # A 10 m house cannot sit closer than 10 m centre-to-centre; the wide
        # sampled lots put the neighbour up to about 17 m out.
        assert 10.0 <= active.center_x_m - west.center_x_m <= 17.0
        assert 10.0 <= east.center_x_m - active.center_x_m <= 17.0


def test_inner_urban_context_lots_clear_fixed_task_envelope_for_fixed_seed() -> None:
    scene = ResidentialSceneGenerator().generate(300, "dublin-inner-urban-terrace")
    nearest_lots = {
        item.semantic_id: item
        for item in scene.objects
        if item.semantic_id
        in {
            "context.property.neighbour-row.west.1.lot",
            "context.property.neighbour-row.east.1.lot",
        }
    }

    assert len(nearest_lots) == 2
    assert (
        nearest_lots[
            "context.property.neighbour-row.west.1.lot"
        ].geometry.world_frame_bounds.maximum.x_m
        < -0.5
    )
    assert (
        nearest_lots[
            "context.property.neighbour-row.east.1.lot"
        ].geometry.world_frame_bounds.minimum.x_m
        > 12.5
    )


def test_lane_datum_and_canonical_house_height_are_shared() -> None:
    scene = ResidentialSceneGenerator().generate(811, "tralee-bungalow-estate")
    canonical_prefixes = {
        decision.split(":canonical_height=", 1)[0].removeprefix(
            "street_context_property:"
        )
        for decision in scene.generation_decisions
        if decision.startswith("street_context_property:")
        and decision.endswith("canonical_height=True")
    }
    heights: set[float] = set()
    bases: set[float] = set()
    for prefix in canonical_prefixes:
        house_objects = tuple(
            item
            for item in scene.objects
            if item.semantic_id.startswith(f"{prefix}.house.")
        )
        bases.add(
            round(
                min(
                    item.geometry.world_frame_bounds.minimum.z_m
                    for item in house_objects
                ),
                3,
            )
        )
        heights.add(
            round(
                max(
                    item.geometry.world_frame_bounds.maximum.z_m
                    for item in house_objects
                )
                - min(
                    item.geometry.world_frame_bounds.minimum.z_m
                    for item in house_objects
                ),
                3,
            )
        )

    assert bases == {0.0}
    assert max(heights) - min(heights) <= 0.05
    assert 5.15 <= min(heights) <= max(heights) <= 5.25


def test_context_appearance_is_seeded_but_reproducible() -> None:
    generator = ResidentialSceneGenerator()

    first = generator.generate(37, "dublin-street-close")
    repeated = generator.generate(37, "dublin-street-close")
    alternate = generator.generate(38, "dublin-street-close")

    assert first == repeated
    assert tuple(
        item for item in first.objects if "street-context" in item.tags
    ) != tuple(item for item in alternate.objects if "street-context" in item.tags)


@pytest.mark.parametrize(
    ("center_x_m", "expected_valid"),
    ((-1.0, True), (-0.9, False), (0.0, False), (-0.45, False)),
    ids=("just-outside", "touching", "inside", "crossing"),
)
def test_visual_context_uses_full_bounds_at_task_envelope(
    center_x_m: float, expected_valid: bool
) -> None:
    scene = ResidentialSceneGenerator().generate(43, "dublin-street-close")
    context_vehicle = next(
        item for item in scene.objects if item.semantic_id == "context.parked-vehicle.1"
    )
    assert isinstance(context_vehicle.geometry, BoxGeometry)
    moved = context_vehicle.model_copy(
        update={
            "geometry": context_vehicle.geometry.model_copy(
                update={
                    "center_x_m": center_x_m,
                    "center_y_m": 1.0,
                    "size_x_m": 0.8,
                    "size_y_m": 0.8,
                }
            )
        }
    )
    mutated = scene.model_copy(
        update={
            "objects": tuple(
                moved if item.semantic_id == moved.semantic_id else item
                for item in scene.objects
            )
        }
    )

    report = SceneValidator().validate(mutated)

    assert report.valid is expected_valid
    assert (SceneValidationReason.VISUAL_ROLE_INTERSECTION in report.reasons) is (
        not expected_valid
    )


def test_context_vehicles_never_become_task_dynamic_changes() -> None:
    scene = ResidentialSceneGenerator().generate(40, "tralee-bungalow-estate")

    assert scene.job_specification.dynamic_job_site_changes
    assert all(
        not semantic_id.startswith("context.")
        for event in scene.job_specification.dynamic_job_site_changes
        for semantic_id in event.affected_scene_object_ids
    )


@pytest.mark.parametrize("seed", (4, 88))
def test_parked_context_vehicles_stay_out_of_the_task_envelope(seed: int) -> None:
    """A narrow carriageway with no verge must not push a parked car over the kerb.

    Both seeds generated a scene whose kerb-side car crossed into the task
    envelope, and the validator refused the whole scene.
    """
    scene = ResidentialSceneGenerator().generate(seed, "dublin-street-close")
    vehicles = tuple(
        item
        for item in scene.objects
        if item.semantic_id.startswith("context.parked-vehicle.")
    )

    assert vehicles
    # The validator's task envelope starts at y = -0.5.
    assert all(
        item.geometry.world_frame_bounds.maximum.y_m <= -0.5 for item in vehicles
    )
