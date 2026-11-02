"""O2 structural-house OpenUSD export coverage."""

from pathlib import Path

import pytest

from robot_cleaner.simulation.infrastructure.openusd.building_structure import (
    export_o2_house_structural_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.scene.features.front_garden.regions import (
    ResidentialRegion,
)
from robot_cleaner.simulation.scene.features.house_structure.extensions import (
    _rear_extension_wall_height_m,
    _validate_extension_wall_spec,
)
from robot_cleaner.simulation.scene.features.house_structure.shell import (
    _validate_window_assembly_clearance,
    build_house_shell,
    build_neighbour_shell,
)
from robot_cleaner.simulation.scene.features.openings.openings import (
    build_front_openings,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (
    ExtensionDoorSpec,
    ExtensionWallSpec,
    ExtensionWindowSpec,
)
from robot_cleaner.simulation.scene.infrastructure.construction.shell_common import (
    HouseLevel,
    HouseShellProfile,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import TriangleMeshGeometry
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import (
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)


def test_o2_structural_stage_contains_actual_grounded_house_shell(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(
        202, "dublin-raised-basement-terrace"
    )
    sidecar = export_o2_house_structural_openusd_stage(specification, tmp_path)

    validate_fixture_openusd_stage(tmp_path / "o2-house-structural.usda", sidecar)
    semantic_ids = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "house.main",
        "house.roof.west",
        "house.roof.east",
        "house.gable.front",
        "house.gutter.front",
        "house.downpipe.front.west",
        "house.downpipe.front.east",
        "house.downpipe.rear.west",
        "house.downpipe.rear.east",
        "house.chimney.main",
        "house.chimney.main.pot",
        "house.window.front.left.pane",
        "house.window.front.left.frame.west",
        "house.door.front",
        "house.door.front.threshold",
        "house.entry.extension.handrail.west.rail",
        "house.entry.extension.handrail.east.rail",
        "house.entry.extension.handrail.west.post.01",
        "house.entry.extension.handrail.east.post.01",
        "rear.extension",
        "rear.extension.roof",
        "rear.extension.gutter.rear",
        "rear.extension.downpipe.rear.east",
        "house.foundation.plinth",
        "job_site.road",
    } <= semantic_ids
    assert {
        "access.entrance-path.paver.1",
        "access.rear-door-landing",
        "access.side-passage",
        "garden.deck.access-step",
        "garden.lawn.front",
        "rear.shed.door",
        "terrain.front-gate-path",
    }.isdisjoint(semantic_ids)


def test_house_facade_finish_is_seeded_catalog_variation_not_profile_hardcoding() -> (
    None
):
    # Five seeds need not reach all five finishes; the point is that the draw
    # is seeded and reproducible rather than fixed per profile.
    expected = {
        MountingSurfaceMaterial.BRICK,
        MountingSurfaceMaterial.RENDER,
        MountingSurfaceMaterial.ROUGHCAST,
        MountingSurfaceMaterial.WEATHERED_PAINTED_MASONRY,
    }
    observed: set[MountingSurfaceMaterial] = set()
    for seed in (101, 202, 606, 12, 8):
        first = build_house_shell("dublin-raised-basement-terrace", seed)
        second = build_house_shell("dublin-raised-basement-terrace", seed)
        first_facades = {
            item.material
            for item in first
            if item.semantic_id.startswith("house.elevation.")
            and item.material is not None
        }
        second_facades = {
            item.material
            for item in second
            if item.semantic_id.startswith("house.elevation.")
            and item.material is not None
        }

        assert first_facades == second_facades
        assert len(first_facades) == 1
        observed.update(first_facades)

    assert observed == expected


def test_door_and_bathroom_privacy_glazing_is_seeded_and_usually_obscured() -> None:
    private_door_count = 0
    door_count = 0
    private_bathroom_count = 0
    seed_count = 48
    for seed in range(seed_count):
        objects = build_house_shell("dublin-raised-basement-terrace", seed)
        repeated = build_house_shell("dublin-raised-basement-terrace", seed)
        privacy_ids = {
            item.semantic_id for item in objects if "privacy-glazing" in item.tags
        }
        assert privacy_ids == {
            item.semantic_id for item in repeated if "privacy-glazing" in item.tags
        }

        door_panes = tuple(item for item in objects if "door-glazing" in item.tags)
        door_count += len(door_panes)
        private_door_count += sum("privacy-glazing" in item.tags for item in door_panes)

        bathroom_panes = tuple(
            item for item in objects if "room-use:bathroom" in item.tags
        )
        assert bathroom_panes
        assert all(
            item.material is MountingSurfaceMaterial.GLASS for item in bathroom_panes
        )
        assert all(
            "rear-glazing" in item.tags or "east-glazing" in item.tags
            for item in bathroom_panes
        )
        bathroom_openings = {
            item.semantic_id.split(".pane", maxsplit=1)[0] for item in bathroom_panes
        }
        assert len(bathroom_openings) == 1
        bathroom_is_private = "privacy-glazing" in bathroom_panes[0].tags
        assert all(
            ("privacy-glazing" in item.tags) is bathroom_is_private
            for item in bathroom_panes
        )
        private_bathroom_count += bathroom_is_private
        assert not any(
            f"opening:{next(iter(bathroom_openings))}" in item.tags for item in objects
        )

    assert 0.65 < private_door_count / door_count < 1.0
    assert 0.65 < private_bathroom_count / seed_count < 1.0


@pytest.mark.parametrize(
    ("semantic_id", "axis", "offset_m", "reason"),
    (
        (
            "house.foundation.plinth",
            "center_x_m",
            2.0,
            "O2_STRUCTURAL_FOUNDATION_JOIN_INVALID",
        ),
        (
            "house.roof.west",
            "center_x_m",
            -20.0,
            "O2_STRUCTURAL_ROOF_PLAN_EXTENT_INVALID",
        ),
        (
            "rear.extension",
            "center_y_m",
            2.0,
            "O2_STRUCTURAL_EXTENSION_JOIN_INVALID",
        ),
        (
            "rear.extension.roof",
            "center_x_m",
            3.0,
            "O2_STRUCTURAL_EXTENSION_ROOF_PLAN_EXTENT_INVALID",
        ),
        (
            "house.downpipe.front.west",
            "center_y_m",
            -1.0,
            "O2_STRUCTURAL_DRAINAGE_JOIN_INVALID",
        ),
    ),
)
def test_o2_structural_stage_rejects_incoherent_relationships_before_backend(
    tmp_path: Path,
    semantic_id: str,
    axis: str,
    offset_m: float,
    reason: str,
) -> None:
    specification = ResidentialSceneGenerator().generate(201, "dublin-reference-01")
    moved_objects = tuple(
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={axis: getattr(item.geometry, axis) + offset_m}
                )
            }
        )
        if item.semantic_id == semantic_id
        else item
        for item in specification.objects
    )

    with pytest.raises(ValueError, match=f"^{reason}$"):
        export_o2_house_structural_openusd_stage(
            specification.model_copy(update={"objects": moved_objects}), tmp_path
        )


def test_o2_fixed_settlement_forms_change_compiled_structural_geometry(
    tmp_path: Path,
) -> None:
    profiles = (
        "dublin-reference-01",
        "dublin-reference-04",
        "dublin-reference-12",
        "tralee-reference-10",
    )
    stages: list[dict[str, str]] = []
    for index, profile_id in enumerate(profiles):
        openusd_stage = export_o2_house_structural_openusd_stage(
            ResidentialSceneGenerator().generate(
                202 + index, profile_id, frontage_grade_deg=0.0
            ),
            tmp_path / profile_id,
        )
        stages.append(
            {
                entry.semantic_id: entry.geometry_digest
                for entry in openusd_stage.entries
            }
        )

    assert len(
        {tuple(sorted(openusd_stage.items())) for openusd_stage in stages}
    ) == len(profiles)
    assert all("house.roof.west" in openusd_stage for openusd_stage in stages)


def test_o2_lot_and_placement_axes_change_only_intended_physical_geometry() -> None:
    generator = ResidentialSceneGenerator()
    baseline = generator.generate(201, "dublin-reference-01", frontage_grade_deg=0.0)
    assert baseline.topology is not None
    topology = baseline.topology
    baseline_objects = {item.semantic_id: item for item in baseline.objects}

    width_scene = generator.generate(
        201,
        "dublin-reference-01",
        frontage_grade_deg=0.0,
        topology_override=topology.model_copy(
            update={
                "lot_width_m": topology.lot_width_m + 0.4,
                "neighbour_east_offset_m": topology.neighbour_east_offset_m + 0.4,
            }
        ),
    )
    width_objects = {item.semantic_id: item for item in width_scene.objects}
    assert width_objects["job_site.road"].geometry.size_x_m == pytest.approx(
        baseline_objects["job_site.road"].geometry.size_x_m + 0.4
    )
    assert (
        width_objects["house.main"].geometry == baseline_objects["house.main"].geometry
    )

    depth_scene = generator.generate(
        201,
        "dublin-reference-01",
        frontage_grade_deg=0.0,
        topology_override=topology.model_copy(
            update={"lot_depth_m": topology.lot_depth_m + 1.0}
        ),
    )
    depth_objects = {item.semantic_id: item for item in depth_scene.objects}
    assert depth_objects["job_site_edge.east.wall"].geometry.size_y_m == pytest.approx(
        baseline_objects["job_site_edge.east.wall"].geometry.size_y_m
        + (0.65 if topology.corner_condition else 1.0)
    )
    assert (
        depth_objects["house.main"].geometry == baseline_objects["house.main"].geometry
    )

    setback_scene = generator.generate(
        201,
        "dublin-reference-01",
        frontage_grade_deg=0.0,
        topology_override=topology.model_copy(
            update={
                "front_setback_m": topology.front_setback_m + 0.4,
                "house_translation": topology.house_translation.model_copy(
                    update={"y_m": topology.house_translation.y_m + 0.4}
                ),
            }
        ),
    )
    setback_house = next(
        item for item in setback_scene.objects if item.semantic_id == "house.main"
    )
    assert setback_house.geometry.center_y_m == pytest.approx(
        baseline_objects["house.main"].geometry.center_y_m + 0.4
    )
    assert (
        setback_house.geometry.size_y_m
        == baseline_objects["house.main"].geometry.size_y_m
    )

    placement_scene = generator.generate(
        201,
        "dublin-reference-01",
        frontage_grade_deg=0.0,
        topology_override=topology.model_copy(
            update={
                "house_translation": topology.house_translation.model_copy(
                    update={"x_m": topology.house_translation.x_m + 0.2}
                )
            }
        ),
    )
    placement_house = next(
        item for item in placement_scene.objects if item.semantic_id == "house.main"
    )
    assert placement_house.geometry.center_x_m == pytest.approx(
        baseline_objects["house.main"].geometry.center_x_m + 0.2
    )
    # The reference house shares its west wall, so the party wall is the lot's
    # west edge and follows the house.  The sampled east edge stays put.
    baseline_lot_x = tuple(vertex.x_m for vertex in baseline.active_lot.vertices)
    placement_lot_x = tuple(
        vertex.x_m for vertex in placement_scene.active_lot.vertices
    )
    assert min(placement_lot_x) == pytest.approx(min(baseline_lot_x) + 0.2)
    assert max(placement_lot_x) == pytest.approx(max(baseline_lot_x))


def test_o2_corner_axis_changes_the_physical_lot_return_not_the_house() -> None:
    generator = ResidentialSceneGenerator()
    baseline = generator.generate(201, "dublin-reference-01", frontage_grade_deg=0.0)
    assert baseline.topology is not None
    toggled = generator.generate(
        201,
        "dublin-reference-01",
        frontage_grade_deg=0.0,
        topology_override=baseline.topology.model_copy(
            update={"corner_condition": not baseline.topology.corner_condition}
        ),
    )
    baseline_objects = {item.semantic_id: item for item in baseline.objects}
    toggled_objects = {item.semantic_id: item for item in toggled.objects}

    assert toggled_objects["job_site_edge.east.wall"].geometry.size_y_m != (
        baseline_objects["job_site_edge.east.wall"].geometry.size_y_m
    )
    assert (
        toggled_objects["house.main"].geometry
        == baseline_objects["house.main"].geometry
    )


def test_o2_house_form_axis_changes_structural_attachment_at_fixed_seed() -> None:
    terrace = {
        item.semantic_id: item
        for item in build_house_shell("dublin-reference-01", 201, house_form="terrace")
    }
    detached = {
        item.semantic_id: item
        for item in build_house_shell(
            "dublin-reference-01", 201, house_form="gabled-detached"
        )
    }

    assert "house.party-wall.west" in terrace
    assert "house.wall.west" not in terrace
    assert "house.wall.west" in detached
    assert "house.party-wall.west" not in detached


def test_o2_terrace_and_semi_detached_forms_compile_physical_party_walls(
    tmp_path: Path,
) -> None:
    attached_profiles = ("dublin-reference-01", "dublin-reference-04")
    for seed, profile_id in enumerate(attached_profiles, start=301):
        specification = ResidentialSceneGenerator().generate(
            seed, profile_id, frontage_grade_deg=0.0
        )
        objects = {item.semantic_id: item for item in specification.objects}
        openusd_stage = export_o2_house_structural_openusd_stage(
            specification, tmp_path / profile_id
        )
        semantic_ids = {entry.semantic_id for entry in openusd_stage.entries}
        party_wall = objects["house.party-wall.west"].geometry.world_frame_bounds
        adjoining_front = [
            item.geometry.world_frame_bounds
            for semantic_id, item in objects.items()
            if semantic_id.startswith(
                "house.adjoining.west.elevation.adjoining-west-front."
            )
        ]
        assert {
            "house.party-wall.west",
            "house.adjoining.west.gable.front",
            "house.adjoining.west.gable.rear",
            "house.adjoining.west.roof.west",
            "house.adjoining.west.door.front",
            "house.adjoining.west.window.front.ground.left.pane",
            "house.adjoining.west.window.front.upper.right.pane",
            "house.adjoining.west.window.rear.ground.left.pane",
            "house.adjoining.west.window.rear.upper.right.pane",
        } <= semantic_ids
        party_wall_centre_x_m = (party_wall.minimum.x_m + party_wall.maximum.x_m) / 2.0
        assert max(bounds.maximum.x_m for bounds in adjoining_front) == pytest.approx(
            party_wall_centre_x_m
        )
        assert all(
            item.owner == "neighbour"
            for semantic_id, item in objects.items()
            if semantic_id.startswith("house.adjoining.west.")
            and semantic_id != "house.adjoining.west.outer-wall"
        )

    detached = ResidentialSceneGenerator().generate(303, "tralee-reference-01")
    detached_ids = {item.semantic_id for item in detached.objects}
    assert "house.wall.west" in detached_ids
    assert "house.party-wall.west" not in detached_ids


def test_o2_rear_extensions_have_profile_driven_windows_and_garden_access() -> None:
    ordinary = ResidentialSceneGenerator().generate(
        201, "dublin-reference-01", frontage_grade_deg=0.0
    )
    glazed = ResidentialSceneGenerator().generate(
        205, "tralee-reference-10", frontage_grade_deg=0.0
    )

    def roots(specification: ResidentialSceneSpec, type: str) -> set[str]:
        return {
            semantic_id.removesuffix(".frame.top")
            for semantic_id in (item.semantic_id for item in specification.objects)
            if semantic_id.startswith("rear.extension.wall.")
            and f".{type}." in semantic_id
            and semantic_id.endswith(".frame.top")
        }

    assert len(roots(ordinary, "window")) == 3
    assert len(roots(ordinary, "door")) == 1
    assert len(roots(glazed, "window")) == 5
    assert len(roots(glazed, "door")) == 1
    assert not any(
        item.semantic_id.startswith("reference.extension.glazing.")
        for item in glazed.objects
    )


def test_o2_extension_rejects_overlapping_window_and_door_apertures() -> None:
    spec = ExtensionWallSpec(
        "garden-facing",
        (ExtensionWindowSpec(1.0, 1.2, 0.8, 1.3),),
        (ExtensionDoorSpec(1.4, 1.0, 2.1),),
    )

    with pytest.raises(ValueError, match="^EXTENSION_OVERLAPPING_APERTURES$"):
        _validate_extension_wall_spec(spec, 5.0, 3.0)


def test_o2_neighbour_context_roofs_have_closed_gable_ends() -> None:
    semantic_ids = {
        item.semantic_id for item in build_neighbour_shell("neighbour.test", 0.0, 0.0)
    }

    assert {
        "neighbour.test.gable.front",
        "neighbour.test.gable.rear",
        "neighbour.test.roof.east",
        "neighbour.test.roof.west",
    } <= semantic_ids


def test_o2_structure_and_openings_share_the_finished_floor_datum() -> None:
    specification = ResidentialSceneGenerator().generate(
        301, "dublin-reference-01", frontage_grade_deg=0.0
    )
    objects = {item.semantic_id: item for item in specification.objects}
    foundation_top_z_m = objects[
        "house.foundation.plinth"
    ].geometry.world_frame_bounds.maximum.z_m
    structural_ids = (
        "house.party-wall.west",
        "house.door.front",
        "house.door.front.threshold",
        "house.downpipe.front.west",
    )
    for semantic_id in structural_ids:
        assert (
            objects[semantic_id].geometry.world_frame_bounds.minimum.z_m
            >= foundation_top_z_m - 1e-6
        )
    assert objects["house.roof.west"].geometry.world_frame_bounds.maximum.z_m > (
        objects["house.party-wall.west"].geometry.world_frame_bounds.maximum.z_m
    )


def test_o2_house_support_binds_frontage_grade_and_garden_ownership() -> None:
    """The compiled terrain datum follows real support, not a nominal height."""
    specification = ResidentialSceneGenerator().generate(
        201, "dublin-reference-01", frontage_grade_deg=12.0
    )
    objects = {item.semantic_id: item for item in specification.objects}
    support = (
        objects.get("house.foundation.plinth") or objects["house.main"]
    ).geometry.world_frame_bounds
    road = objects["job_site.road"].geometry.world_frame_bounds

    assert support.minimum.z_m - road.maximum.z_m == pytest.approx(
        specification.terrain_profile.frontage_target_rise_m
    )
    assert {
        "terrain.entrance-path",
        "job_site.grade.entrance-step.1",
    } <= set(objects)
    assert specification.garden is not None
    for placement in specification.garden.placements:
        item = objects[placement.semantic_id]
        region = specification.garden.region(placement.region_id)
        assert _point_in_region(
            item.geometry.center_x_m, item.geometry.center_y_m, region
        )


def test_o2_fixed_form_controls_include_gable_hip_flat_and_bungalow_geometry(
    tmp_path: Path,
) -> None:
    expected_roof_ids = {
        "dublin-reference-01": {"house.roof.west", "house.roof.east"},
        "dublin-reference-04": {"house.roof.west", "house.roof.east"},
        "dublin-reference-12": {"house.roof.west", "house.roof.ridge"},
        "tralee-reference-01": {"house.roof.west"},
        "tralee-reference-10": {"house.roof.west", "house.roof.east"},
    }
    for index, (profile_id, expected_ids) in enumerate(expected_roof_ids.items()):
        openusd_stage = export_o2_house_structural_openusd_stage(
            ResidentialSceneGenerator().generate(201 + index, profile_id),
            tmp_path / profile_id,
        )
        semantic_ids = {entry.semantic_id for entry in openusd_stage.entries}
        assert expected_ids <= semantic_ids
        if profile_id == "tralee-reference-01":
            assert {
                "house.roof.fascia.front",
                "house.roof.fascia.rear",
                "house.roof.fascia.west",
                "house.roof.fascia.east",
            } <= semantic_ids
        assert {
            "rear.extension",
            "rear.extension.roof",
            "rear.extension.gutter.rear",
            "rear.extension.downpipe.rear.east",
        } <= semantic_ids


def test_o2_chimney_penetrates_its_roof_for_each_fixed_structural_form() -> None:
    """A roof penetration cannot float above a flat, hip, or gable roof."""
    for seed, profile_id in (
        (201, "dublin-reference-01"),
        (202, "dublin-reference-04"),
        (203, "dublin-reference-12"),
        (204, "tralee-reference-01"),
        (205, "tralee-reference-10"),
    ):
        objects = {
            item.semantic_id: item
            for item in ResidentialSceneGenerator()
            .generate(seed, profile_id, frontage_grade_deg=0.0)
            .objects
        }
        chimney_bounds = objects["house.chimney.main"].geometry.world_frame_bounds
        roof_bounds = objects["house.roof.west"].geometry.world_frame_bounds
        assert chimney_bounds.minimum.z_m <= roof_bounds.maximum.z_m


def test_o2_hip_roof_chimney_remains_visible_above_its_local_roof_plane() -> None:
    """The villa's hip chimney must not be hidden inside its roof envelope."""
    objects = {
        item.semantic_id: item
        for item in ResidentialSceneGenerator()
        .generate(203, "dublin-reference-12", frontage_grade_deg=0.0)
        .objects
    }
    chimney_bounds = objects["house.chimney.main"].geometry.world_frame_bounds
    roof_bounds = objects["house.roof.west"].geometry.world_frame_bounds
    assert chimney_bounds.maximum.z_m > roof_bounds.maximum.z_m


def test_o2_full_width_extension_recipe_compiles_a_real_rear_extension() -> None:
    """A reference condition must not leave an opaque front-elevation proxy."""
    objects = {
        item.semantic_id: item
        for item in ResidentialSceneGenerator()
        .generate(204, "tralee-reference-01", frontage_grade_deg=0.0)
        .objects
    }
    assert "reference.extension.full-width" not in objects
    assert not any(
        semantic_id.startswith("reference.extension.glazing.")
        for semantic_id in objects
    )
    extension_bounds = objects["rear.extension"].geometry.world_frame_bounds
    assert extension_bounds.maximum.x_m - extension_bounds.minimum.x_m == pytest.approx(
        8.4
    )


@pytest.mark.parametrize(
    ("seed", "profile_id"),
    (
        (201, "dublin-reference-01"),
        (202, "dublin-reference-04"),
        (204, "tralee-reference-01"),
    ),
)
def test_o2_extension_roof_edge_clears_overlapping_upper_rear_sills(
    seed: int, profile_id: str
) -> None:
    """The complete roof edge must leave visible masonry below upper windows."""
    specification = ResidentialSceneGenerator().generate(
        seed, profile_id, frontage_grade_deg=0.0
    )
    objects = {item.semantic_id: item for item in specification.objects}
    extension = objects["rear.extension"].geometry.world_frame_bounds
    overlapping_upper_sills = [
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.semantic_id.startswith("house.window.rear.upper.")
        and item.semantic_id.endswith(".sill")
        and item.geometry.world_frame_bounds.minimum.x_m < extension.maximum.x_m
        and item.geometry.world_frame_bounds.maximum.x_m > extension.minimum.x_m
    ]
    roof_edge_top_z_m = max(
        item.geometry.world_frame_bounds.maximum.z_m
        for item in specification.objects
        if item.semantic_id == "rear.extension.roof"
        or item.semantic_id.startswith("rear.extension.roof.fascia.")
    )

    assert overlapping_upper_sills
    assert roof_edge_top_z_m <= (
        min(bounds.minimum.z_m for bounds in overlapping_upper_sills) - 0.15 + 1e-6
    )


def test_o2_bungalow_extension_keeps_default_wall_height_without_upper_sills() -> None:
    specification = ResidentialSceneGenerator().generate(
        205, "tralee-reference-10", frontage_grade_deg=0.0
    )
    objects = {item.semantic_id: item for item in specification.objects}
    floor_z_m = objects[
        "house.foundation.plinth"
    ].geometry.world_frame_bounds.maximum.z_m

    assert not any(
        item.semantic_id.startswith("house.window.rear.upper.")
        and item.semantic_id.endswith(".sill")
        for item in specification.objects
    )
    assert objects["rear.extension.roof"].geometry.world_frame_bounds.minimum.z_m == (
        pytest.approx(floor_z_m + 3.0)
    )


def test_o2_extension_height_fails_closed_when_upper_sill_is_too_low() -> None:
    specification = ResidentialSceneGenerator().generate(
        201, "dublin-reference-01", frontage_grade_deg=0.0
    )
    objects = {item.semantic_id: item for item in specification.objects}
    extension = objects["rear.extension"].geometry.world_frame_bounds
    floor_z_m = objects[
        "house.foundation.plinth"
    ].geometry.world_frame_bounds.maximum.z_m
    lowered_objects = [
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={"center_z_m": floor_z_m + 2.0}
                )
            }
        )
        if item.semantic_id == "house.window.rear.upper.centre.sill"
        else item
        for item in specification.objects
    ]

    with pytest.raises(
        ValueError, match="^O2_EXTENSION_UPPER_WINDOW_CLEARANCE_UNACHIEVABLE$"
    ):
        _rear_extension_wall_height_m(
            lowered_objects,
            centre_x_m=(extension.minimum.x_m + extension.maximum.x_m) / 2.0,
            width_m=extension.maximum.x_m - extension.minimum.x_m,
            floor_z_m=floor_z_m,
        )


def test_o2_extension_window_is_a_shallow_framed_wall_local_assembly() -> None:
    """Extension glass must not become an unframed wall-depth pane slab."""
    objects = {
        item.semantic_id: item
        for item in ResidentialSceneGenerator()
        .generate(201, "dublin-reference-01", frontage_grade_deg=0.0)
        .objects
    }
    root = "rear.extension.wall.front-right.window.1"
    pane = objects[f"{root}.pane.0.0"]
    frame = objects[f"{root}.frame.start"]
    sill = objects[f"{root}.sill"]
    wall_outer_x_m = max(
        item.geometry.world_frame_bounds.maximum.x_m
        for semantic_id, item in objects.items()
        if semantic_id.startswith("rear.extension.wall.front-right.wall-band.")
    )

    assert pane.geometry.size_x_m == pytest.approx(0.035)
    assert frame.geometry.world_frame_bounds.maximum.x_m < wall_outer_x_m
    # The glass is seated inside the frame's depth, so the frame closes the
    # aperture all round instead of standing in front of a floating pane.
    assert (
        frame.geometry.world_frame_bounds.minimum.x_m
        < pane.geometry.world_frame_bounds.minimum.x_m
    )
    assert (
        pane.geometry.world_frame_bounds.maximum.x_m
        < frame.geometry.world_frame_bounds.maximum.x_m
    )
    assert sill.geometry.world_frame_bounds.maximum.x_m > wall_outer_x_m
    assert {
        f"{root}.frame.start",
        f"{root}.frame.end",
        f"{root}.frame.bottom",
        f"{root}.frame.top",
        f"{root}.transom.1",
    } <= set(objects)
    assert all(
        objects[semantic_id].scene_object_type is SceneObjectType.WINDOW_FRAME
        for semantic_id in objects
        if semantic_id.startswith(f"{root}.frame.")
        or semantic_id.startswith(f"{root}.transom.")
    )


def test_o2_front_windows_are_recessed_behind_a_projecting_sill() -> None:
    """The cleaning target sits behind the masonry edge and sill obstruction."""
    objects = {
        item.semantic_id: item
        for item in build_house_shell(
            "dublin-reference-01", 201, house_form="gabled-detached"
        )
    }
    root = "house.window.front.left"
    outer_face_y_m = min(
        item.geometry.world_frame_bounds.minimum.y_m
        for semantic_id, item in objects.items()
        if semantic_id.startswith("house.elevation.front.")
    )
    frame = objects[f"{root}.frame.west"].geometry.world_frame_bounds
    pane = objects[f"{root}.pane"].geometry.world_frame_bounds
    sill = objects[f"{root}.sill"].geometry.world_frame_bounds

    assert frame.minimum.y_m > outer_face_y_m
    # Recessed, but enclosed: the glass sits inside the frame's own depth. A
    # pane behind the frame's back face shows a slot all round, most visibly
    # where the two slots meet at a corner.
    assert frame.minimum.y_m < pane.minimum.y_m
    assert pane.maximum.y_m < frame.maximum.y_m
    assert sill.minimum.y_m < outer_face_y_m


def test_o2_villa_keeps_its_conventional_hip_roof_facade_clear() -> None:
    """The fixed villa is the ordinary six-window form, not an O4 showcase."""
    identifiers = {
        item.semantic_id
        for item in ResidentialSceneGenerator()
        .generate(203, "dublin-reference-12", frontage_grade_deg=0.0)
        .objects
    }
    assert "house.dormer.pane" not in identifiers
    assert not any(
        identifier.startswith("house.window.complex.") for identifier in identifiers
    )


def test_o2_structural_relationships_keep_apertures_roofs_extensions_and_drainage_coherent() -> (
    None
):
    specification = ResidentialSceneGenerator().generate(
        202, "dublin-raised-basement-terrace"
    )
    objects = {item.semantic_id: item for item in specification.objects}
    front_facade = [
        item
        for item in specification.objects
        if "front-elevation" in item.tags
        and item.scene_object_type is SceneObjectType.ELEVATION_WALL
    ]
    apertures = [
        item
        for item in specification.objects
        if item.scene_object_type in {SceneObjectType.PANE, SceneObjectType.DOOR}
        and item.semantic_id.startswith(("house.window.front", "house.door.front"))
    ]
    assert apertures
    assert not any(
        _positive_overlap_xz(elevation, aperture)
        for elevation in front_facade
        for aperture in apertures
    )

    house = objects["house.main"].geometry.world_frame_bounds
    roof_bounds = [
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.semantic_id.startswith("house.roof.")
        and item.scene_object_type is SceneObjectType.ROOF
    ]
    assert min(bounds.minimum.x_m for bounds in roof_bounds) <= house.minimum.x_m
    assert max(bounds.maximum.x_m for bounds in roof_bounds) >= house.maximum.x_m
    assert min(bounds.minimum.y_m for bounds in roof_bounds) <= house.minimum.y_m
    assert max(bounds.maximum.y_m for bounds in roof_bounds) >= house.maximum.y_m

    extension = objects["rear.extension"].geometry.world_frame_bounds
    extension_roof = objects["rear.extension.roof"].geometry.world_frame_bounds
    assert extension.minimum.y_m <= house.maximum.y_m + 0.2
    assert extension.minimum.y_m >= house.maximum.y_m - 0.3
    assert extension_roof.minimum.x_m <= extension.minimum.x_m
    assert extension_roof.maximum.x_m >= extension.maximum.x_m
    assert extension_roof.minimum.y_m <= extension.minimum.y_m + 0.05
    assert extension_roof.maximum.y_m >= extension.maximum.y_m - 0.05
    assert {
        "rear.extension.roof.fascia.house-facing",
        "rear.extension.roof.fascia.garden-facing",
        "rear.extension.roof.fascia.west",
        "rear.extension.roof.fascia.east",
    } <= set(objects)
    for semantic_id in (
        "rear.extension.roof.fascia.house-facing",
        "rear.extension.roof.fascia.garden-facing",
        "rear.extension.roof.fascia.west",
        "rear.extension.roof.fascia.east",
    ):
        fascia = objects[semantic_id].geometry.world_frame_bounds
        assert fascia.minimum.z_m < extension_roof.maximum.z_m
        assert fascia.maximum.z_m > extension_roof.minimum.z_m

    rear_gutter = objects["rear.extension.gutter.rear"].geometry.world_frame_bounds
    rear_downpipe = objects[
        "rear.extension.downpipe.rear.east"
    ].geometry.world_frame_bounds
    assert rear_gutter.minimum.z_m <= extension_roof.maximum.z_m
    assert rear_gutter.maximum.z_m >= extension_roof.minimum.z_m
    assert rear_downpipe.maximum.z_m >= rear_gutter.minimum.z_m
    house_foundation_top_z_m = objects[
        "house.foundation.plinth"
    ].geometry.world_frame_bounds.maximum.z_m
    assert abs(extension.maximum.z_m - house_foundation_top_z_m) < 1e-6
    assert all(
        item.geometry.world_frame_bounds.minimum.z_m >= house_foundation_top_z_m - 1e-6
        for item in specification.objects
        if item.parent_id == "rear.extension"
    )


def test_o2_gable_end_is_a_closed_vertical_triangle_mesh() -> None:
    specification = ResidentialSceneGenerator().generate(201, "dublin-reference-01")
    gable = next(
        item
        for item in specification.objects
        if item.semantic_id == "house.gable.front"
    ).geometry
    assert isinstance(gable.shared_geometry, TriangleMeshGeometry)
    mesh = gable.shared_geometry
    assert len(mesh.vertices) == 6
    assert len(mesh.faces) == 8
    assert {vertex.y_m for vertex in mesh.vertices} == {
        -gable.size_y_m / 2.0,
        gable.size_y_m / 2.0,
    }
    assert min(vertex.z_m for vertex in mesh.vertices) == -gable.size_z_m / 2.0
    assert max(vertex.z_m for vertex in mesh.vertices) == gable.size_z_m / 2.0


def test_o2_complex_glazing_is_reserved_for_named_house_variants() -> None:
    ordinary_ids = {
        item.semantic_id
        for item in ResidentialSceneGenerator()
        .generate(201, "dublin-reference-01", frontage_grade_deg=0.0)
        .objects
    }
    complex_ids = {
        item.semantic_id
        for item in ResidentialSceneGenerator()
        .generate(101, "dublin-raised-basement-terrace", frontage_grade_deg=0.0)
        .objects
    }
    assert "house.dormer.pane" not in ordinary_ids
    assert "house.window.gable.front.pane.triangle" in complex_ids
    assert not any(
        identifier.startswith("house.window.complex.") for identifier in complex_ids
    )


def test_o2_rejects_overlapping_distinct_window_assembly_envelopes() -> None:
    """An added window may not occupy an existing frame's exterior volume."""
    objects = (
        ResidentialSceneGenerator()
        .generate(201, "dublin-reference-01", frontage_grade_deg=0.0)
        .objects
    )
    source = next(
        item
        for item in objects
        if item.semantic_id == "house.window.front.left.frame.west"
    )
    overlapping = source.model_copy(
        update={"semantic_id": "house.window.front.synthetic.frame.west"}
    )

    with pytest.raises(
        ValueError,
        match=(
            "HOUSE_WINDOW_ASSEMBLY_OVERLAP:house.window.front.left:"
            "house.window.front.synthetic"
        ),
    ):
        _validate_window_assembly_clearance([source, overlapping])


def test_o2_allows_distinct_non_overlapping_window_assembly_envelopes() -> None:
    """The validator preserves legitimate separated facade windows."""
    objects = (
        ResidentialSceneGenerator()
        .generate(201, "dublin-reference-01", frontage_grade_deg=0.0)
        .objects
    )
    left = next(
        item
        for item in objects
        if item.semantic_id == "house.window.front.left.frame.west"
    )
    right = next(
        item
        for item in objects
        if item.semantic_id == "house.window.front.right.frame.east"
    )

    _validate_window_assembly_clearance([left, right])


def test_o2_ordinary_front_elevation_stacks_upper_windows_over_lower_bays() -> None:
    """Ordinary two-storey houses use shared vertical window bay lines."""
    objects = {
        item.semantic_id: item
        for item in ResidentialSceneGenerator()
        .generate(204, "tralee-reference-01", frontage_grade_deg=0.0)
        .objects
    }
    for lower_id, upper_id in (
        ("house.window.front.left.pane", "house.window.front.upper.left.pane"),
        ("house.window.front.right.pane", "house.window.front.upper.right.pane"),
    ):
        assert (
            abs(
                objects[lower_id].geometry.center_x_m
                - objects[upper_id].geometry.center_x_m
            )
            < 1e-9
        )


def test_o2_two_by_two_and_two_by_three_elevations_have_three_mirrorable_patterns() -> (
    None
):
    """Frontage patterns are explicit bay compositions, not fitted leftovers."""

    def centres(window_count: int, pattern: int, mirrored: bool) -> tuple[float, ...]:
        profile = HouseShellProfile(
            width_m=12.0 if window_count == 3 else 10.8,
            depth_m=6.0,
            eaves_z_m=5.6,
            roof_pitch_deg=32.0,
            front_y_m=7.8,
            levels=(HouseLevel("ground", 0.1), HouseLevel("upper", 2.9)),
            entrance_level="ground",
            front_window_count=window_count,
            front_elevation_pattern=pattern,
            front_elevation_mirrored=mirrored,
        )
        return tuple(
            opening.centre_u_m
            for opening in build_front_openings(profile)
            if opening.semantic_stem.startswith("house.window.front.")
            and ".upper." not in opening.semantic_stem
        )

    for window_count in (2, 3):
        patterns = {centres(window_count, pattern, False) for pattern in range(3)}
        assert len(patterns) == 3
        assert centres(window_count, 1, True) == tuple(
            -centre for centre in reversed(centres(window_count, 1, False))
        )


@pytest.mark.parametrize(
    ("levels", "entrance_level", "expected_reason"),
    (
        (
            (HouseLevel("upper", 2.9), HouseLevel("ground", 0.1)),
            "ground",
            "HOUSE_LEVEL_ELEVATIONS_INVALID",
        ),
        (
            (HouseLevel("ground", 0.1), HouseLevel("upper", 2.9)),
            "principal",
            "HOUSE_LEVEL_REFERENCE_UNKNOWN",
        ),
        (
            (HouseLevel("lower-ground", 0.1), HouseLevel("principal", 2.8)),
            "principal",
            "HOUSE_ENTRANCE_ACCESS_STRUCTURE_INVALID",
        ),
    ),
)
def test_o2_house_level_stack_rejects_invalid_elevations_and_references(
    levels: tuple[HouseLevel, ...], entrance_level: str, expected_reason: str
) -> None:
    with pytest.raises(ValueError, match=expected_reason):
        HouseShellProfile(
            width_m=10.8,
            depth_m=6.0,
            eaves_z_m=5.6,
            roof_pitch_deg=32.0,
            front_y_m=7.8,
            levels=levels,
            entrance_level=entrance_level,
        )


def test_o2_offset_entry_pattern_keeps_porch_clear_of_window_assemblies() -> None:
    """The most compact mirrored pattern still reserves a physical porch bay."""
    objects = (
        ResidentialSceneGenerator()
        .generate(2, "tralee-wide-gated-semi", frontage_grade_deg=0.0)
        .objects
    )
    canopy = next(item for item in objects if item.semantic_id == "house.porch.canopy")
    front_windows = tuple(
        item for item in objects if item.semantic_id.startswith("house.window.front.")
    )

    assert front_windows
    assert not any(_positive_overlap_xz(canopy, window) for window in front_windows)


def _positive_overlap_xz(first: SceneObject, second: SceneObject) -> bool:
    first_bounds = first.geometry.world_frame_bounds
    second_bounds = second.geometry.world_frame_bounds
    return min(first_bounds.maximum.x_m, second_bounds.maximum.x_m) > max(
        first_bounds.minimum.x_m, second_bounds.minimum.x_m
    ) and min(first_bounds.maximum.z_m, second_bounds.maximum.z_m) > max(
        first_bounds.minimum.z_m, second_bounds.minimum.z_m
    )


def _point_in_region(x_m: float, y_m: float, region: ResidentialRegion) -> bool:
    """Keep the regression assertion focused on compiled garden ownership."""
    vertices = region.polygon.vertices
    return min(vertex.x_m for vertex in vertices) <= x_m <= max(
        vertex.x_m for vertex in vertices
    ) and min(vertex.y_m for vertex in vertices) <= y_m <= max(
        vertex.y_m for vertex in vertices
    )


def test_o2_extension_door_glazing_is_held_by_the_opening_panel_plane() -> None:
    """A pane ahead of its opening panel is a window in front of the door."""
    objects = {
        item.semantic_id: item
        for item in ResidentialSceneGenerator()
        .generate(201, "dublin-reference-01", frontage_grade_deg=0.0)
        .objects
    }
    root = "rear.extension.wall.garden-facing.door.1"

    for glazing_id, stile_id in (
        (f"{root}.glazing", f"{root}.opening-panel.stile.west"),
        (
            f"{root}.opening-panel.east.glazing",
            f"{root}.opening-panel.east.stile.west",
        ),
    ):
        glazing = objects[glazing_id].geometry
        # The opening panel is thin along the wall normal; the axis with the
        # smaller glazing size is that normal for either elevation of the
        # extension.
        axis = "x" if glazing.size_x_m < glazing.size_y_m else "y"
        stile = objects[stile_id].geometry.world_frame_bounds
        pane = glazing.world_frame_bounds
        minimum = getattr(stile.minimum, f"{axis}_m")
        maximum = getattr(stile.maximum, f"{axis}_m")
        pane_minimum = getattr(pane.minimum, f"{axis}_m")
        pane_maximum = getattr(pane.maximum, f"{axis}_m")

        assert minimum < pane_minimum < pane_maximum < maximum
