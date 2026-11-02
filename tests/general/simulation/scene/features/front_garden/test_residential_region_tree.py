"""Acceptance and property coverage for M8 SITE-1 residential region trees."""

from __future__ import annotations

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.scene.features.front_garden.regions import (
    DeliberateRegionConnection,
    DerivedRegionRelationship,
    RegionCapabilityManifest,
    RegionTreeError,
    RegionTreeReason,
    RegionUse,
    ResidentialRegion,
    ResidentialRegionTree,
    compile_region_tree,
)
from robot_cleaner.simulation.scene.features.terrain.models import (
    VerticalExtentBand,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)


def _rectangle(left: float, bottom: float, right: float, top: float) -> Polygon2D:
    return Polygon2D(
        vertices=(
            Point2D(x_m=left, y_m=bottom),
            Point2D(x_m=right, y_m=bottom),
            Point2D(x_m=right, y_m=top),
            Point2D(x_m=left, y_m=top),
        )
    )


def _region(
    region_id: str,
    parent_region_id: str | None,
    polygon: Polygon2D,
    use: RegionUse,
    *,
    traversable: bool = True,
    vertical_extent: VerticalExtentBand = VerticalExtentBand(
        minimum_z_m=0.0, maximum_z_m=0.0
    ),
    anchors: tuple[str, ...] = (),
) -> ResidentialRegion:
    return ResidentialRegion(
        region_id=region_id,
        parent_region_id=parent_region_id,
        polygon=polygon,
        vertical_extent_band=vertical_extent,
        material=MountingSurfaceMaterial.GRASS,
        use=use,
        traversable=traversable,
        anchor_ids=anchors,
    )


def _tree() -> ResidentialRegionTree:
    return ResidentialRegionTree(
        root_region_id="job-site",
        regions=(
            _region("job-site", None, _rectangle(0.0, 0.0, 12.0, 8.0), RegionUse.FRONT),
            _region("lawn", "job-site", _rectangle(0.0, 0.0, 5.0, 5.0), RegionUse.LAWN),
            _region(
                "nested-bed",
                "lawn",
                _rectangle(1.0, 1.0, 2.0, 2.0),
                RegionUse.BED,
                traversable=False,
            ),
            _region(
                "path",
                "job-site",
                _rectangle(5.0, 0.0, 7.0, 5.0),
                RegionUse.PATH,
                anchors=("path.gate",),
            ),
            _region(
                "raised-patio",
                "job-site",
                _rectangle(7.0, 0.0, 9.0, 5.0),
                RegionUse.PATIO,
                vertical_extent=VerticalExtentBand(minimum_z_m=0.2, maximum_z_m=0.2),
                anchors=("patio.gate",),
            ),
            _region(
                "separated-bed",
                "job-site",
                _rectangle(10.0, 0.0, 11.0, 1.0),
                RegionUse.BED,
                traversable=False,
            ),
        ),
        connections=(
            DeliberateRegionConnection(
                connection_id="gate.path-patio",
                source_region_id="path",
                target_region_id="raised-patio",
                source_anchor_id="path.gate",
                target_anchor_id="patio.gate",
                permits_traversal=True,
                blocks_visibility=True,
            ),
        ),
    )


def _relationship(
    tree: ResidentialRegionTree, first: str, second: str
) -> DerivedRegionRelationship:
    compiled = compile_region_tree(tree)
    return next(
        item
        for item in compiled.relationships
        if {item.first_region_id, item.second_region_id} == {first, second}
    )


def test_relationships_are_derived_for_nested_touching_separated_multilevel_and_gated_regions() -> (
    None
):
    tree = _tree()
    touching = _relationship(tree, "lawn", "path")
    separated = _relationship(tree, "lawn", "separated-bed")
    multilevel = _relationship(tree, "path", "raised-patio")
    nested = _relationship(tree, "lawn", "nested-bed")

    assert (
        touching.adjacent
        and touching.connected
        and touching.shared_job_site_edge_m == 5.0
    )
    assert not separated.adjacent and not separated.connected
    assert multilevel.adjacent and multilevel.connected and not multilevel.visible
    assert not nested.adjacent and not nested.connected
    assert multilevel.deliberate_connection_ids == ("gate.path-patio",)


@pytest.mark.parametrize(
    ("tree", "reason"),
    [
        (
            _tree().model_copy(
                update={
                    "regions": tuple(
                        region.model_copy(update={"parent_region_id": "lawn"})
                        if region.region_id == "job-site"
                        else region
                        for region in _tree().regions
                    )
                }
            ),
            RegionTreeReason.CYCLE,
        ),
        (
            _tree().model_copy(
                update={
                    "regions": tuple(
                        region.model_copy(
                            update={
                                "polygon": region.polygon.model_copy(
                                    update={
                                        "vertices": (
                                            Point2D(x_m=0.0, y_m=0.0),
                                            Point2D(x_m=1.0, y_m=1.0),
                                            Point2D(x_m=0.0, y_m=1.0),
                                            Point2D(x_m=1.0, y_m=0.0),
                                        )
                                    }
                                )
                            }
                        )
                        if region.region_id == "lawn"
                        else region
                        for region in _tree().regions
                    )
                }
            ),
            RegionTreeReason.INVALID_POLYGON,
        ),
        (
            _tree().model_copy(
                update={
                    "connections": (
                        _tree()
                        .connections[0]
                        .model_copy(update={"target_anchor_id": "missing.anchor"}),
                    )
                }
            ),
            RegionTreeReason.DISCONNECTED_REQUIRED_ANCHOR,
        ),
        (
            ResidentialRegionTree(
                root_region_id="job-site",
                regions=(
                    _region(
                        "first",
                        "job-site",
                        _rectangle(0.0, 0.0, 6.0, 5.0),
                        RegionUse.LAWN,
                    ),
                    _region(
                        "job-site",
                        None,
                        _rectangle(0.0, 0.0, 10.0, 8.0),
                        RegionUse.FRONT,
                    ),
                    _region(
                        "second",
                        "job-site",
                        _rectangle(5.0, 0.0, 8.0, 5.0),
                        RegionUse.BED,
                    ),
                ),
                capability_manifest=RegionCapabilityManifest(
                    forbidden_overlap_uses=((RegionUse.LAWN, RegionUse.BED),)
                ),
            ),
            RegionTreeReason.FORBIDDEN_OVERLAP,
        ),
    ],
)
def test_invalid_tree_inputs_fail_with_named_reasons(
    tree: ResidentialRegionTree, reason: RegionTreeReason
) -> None:
    with pytest.raises(RegionTreeError) as raised:
        compile_region_tree(tree)
    assert raised.value.reason is reason


def test_child_edge_escaping_a_concave_parent_fails_before_compilation() -> None:
    concave_parent = Polygon2D(
        vertices=(
            Point2D(x_m=0.0, y_m=0.0),
            Point2D(x_m=4.0, y_m=0.0),
            Point2D(x_m=4.0, y_m=1.0),
            Point2D(x_m=1.0, y_m=1.0),
            Point2D(x_m=1.0, y_m=4.0),
            Point2D(x_m=0.0, y_m=4.0),
        )
    )
    escaping_child = Polygon2D(
        vertices=(
            Point2D(x_m=0.5, y_m=3.5),
            Point2D(x_m=3.5, y_m=0.5),
            Point2D(x_m=0.5, y_m=0.5),
        )
    )
    tree = ResidentialRegionTree(
        root_region_id="job-site",
        regions=(
            _region("child", "job-site", escaping_child, RegionUse.LAWN),
            _region("job-site", None, concave_parent, RegionUse.FRONT),
        ),
    )

    with pytest.raises(RegionTreeError) as raised:
        compile_region_tree(tree)

    assert raised.value.reason is RegionTreeReason.OUTSIDE_PARENT


def test_ten_thousand_bounded_valid_and_invalid_trees_have_stable_results() -> None:
    for seed in range(10_000):
        offset = (seed % 19) * 0.1
        valid = ResidentialRegionTree(
            root_region_id="job-site",
            regions=(
                _region(
                    "child",
                    "job-site",
                    _rectangle(offset, 0.0, offset + 2.0, 2.0),
                    RegionUse.LAWN,
                ),
                _region(
                    "job-site", None, _rectangle(0.0, 0.0, 10.0, 10.0), RegionUse.FRONT
                ),
            ),
        )
        if seed % 2 == 0:
            assert compile_region_tree(valid).regions[0].region_id == "child"
        else:
            invalid = valid.model_copy(
                update={
                    "regions": (
                        valid.regions[0].model_copy(
                            update={"parent_region_id": "missing"}
                        ),
                        valid.regions[1],
                    )
                }
            )
            with pytest.raises(RegionTreeError) as raised:
                compile_region_tree(invalid)
            assert raised.value.reason is RegionTreeReason.MISSING_PARENT
