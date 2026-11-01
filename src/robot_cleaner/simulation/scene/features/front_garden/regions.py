"""Rooted residential region trees with geometry-derived job-site relationships."""

from __future__ import annotations

from enum import StrEnum
from math import isclose
from typing import Annotated, Iterable

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)


class RegionUse(StrEnum):
    """Semantic use of a job-site region; relationships are never keyed on it."""

    FRONT = "FRONT"
    SIDE = "SIDE"
    REAR = "REAR"
    LAWN = "LAWN"
    BED = "BED"
    DRIVE = "DRIVE"
    PATH = "PATH"
    PATIO = "PATIO"
    DECK = "DECK"
    GRAVEL = "GRAVEL"
    RETAINING = "RETAINING"
    WATER_EXCLUSION = "WATER_EXCLUSION"
    STRUCTURE = "STRUCTURE"


class RegionTreeReason(StrEnum):
    """Stable reasons that reject invalid region input before consumers receive it."""

    DUPLICATE_REGION = "DUPLICATE_REGION"
    MISSING_ROOT = "MISSING_ROOT"
    MISSING_PARENT = "MISSING_PARENT"
    CYCLE = "CYCLE"
    MULTIPLE_OWNERS = "MULTIPLE_OWNERS"
    INVALID_POLYGON = "INVALID_POLYGON"
    OUTSIDE_PARENT = "OUTSIDE_PARENT"
    FORBIDDEN_OVERLAP = "FORBIDDEN_OVERLAP"
    DISCONNECTED_REQUIRED_ANCHOR = "DISCONNECTED_REQUIRED_ANCHOR"
    INVALID_CONNECTION_REFERENCE = "INVALID_CONNECTION_REFERENCE"
    UNSTABLE_ORDERING = "UNSTABLE_ORDERING"


class RegionTreeError(ValueError):
    """Named rejection with all relevant input identities retained for review."""

    def __init__(self, reason: RegionTreeReason, involved_ids: Iterable[str]) -> None:
        self.reason = reason
        self.involved_ids = tuple(sorted(involved_ids))
        super().__init__(f"{reason}: {', '.join(self.involved_ids)}")


class ElevationBand(BaseModel):
    """Closed vertical band in job-site metres, independent from terrain sampling."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum_z_m: float
    maximum_z_m: float

    def overlaps(self, other: "ElevationBand") -> bool:
        return (
            self.minimum_z_m <= other.maximum_z_m
            and other.minimum_z_m <= self.maximum_z_m
        )


class ResidentialRegion(BaseModel):
    """One containment-tree node with local geometry and deliberate anchor names."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    region_id: Annotated[str, Field(min_length=1)]
    parent_region_id: str | None = None
    polygon: Polygon2D
    elevation_band: ElevationBand
    material: MountingSurfaceMaterial
    use: RegionUse
    traversable: bool
    contents: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    anchor_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()


class DeliberateRegionConnection(BaseModel):
    """Explicit access or blockage intent used only where geometry loses that intent."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    connection_id: Annotated[str, Field(min_length=1)]
    source_region_id: Annotated[str, Field(min_length=1)]
    target_region_id: Annotated[str, Field(min_length=1)]
    source_anchor_id: Annotated[str, Field(min_length=1)]
    target_anchor_id: Annotated[str, Field(min_length=1)]
    permits_traversal: bool = True
    blocks_visibility: bool = False
    required: bool = True


class RegionCapabilityManifest(BaseModel):
    """Capability-owned overlap policy without dispatching on the semantic type."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    forbidden_overlap_uses: tuple[tuple[RegionUse, RegionUse], ...] = ()

    def forbids_overlap(self, first: RegionUse, second: RegionUse) -> bool:
        return (first, second) in self.forbidden_overlap_uses or (
            second,
            first,
        ) in self.forbidden_overlap_uses


class ResidentialRegionTree(BaseModel):
    """Bounded rooted job-site input; adjacency and connectivity are not stored."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    root_region_id: Annotated[str, Field(min_length=1)]
    regions: Annotated[
        tuple[ResidentialRegion, ...], Field(min_length=1, max_length=128)
    ]
    connections: tuple[DeliberateRegionConnection, ...] = ()
    capability_manifest: RegionCapabilityManifest = RegionCapabilityManifest()


class DerivedRegionRelationship(BaseModel):
    """Geometry-derived relationship plus the job site edge both regions share."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first_region_id: str
    second_region_id: str
    shared_job_site_edge_m: float
    adjacent: bool
    visible: bool
    connected: bool
    deliberate_connection_ids: tuple[str, ...] = ()


class CompiledResidentialRegionTree(BaseModel):
    """Kept validated tree and pairwise relationships for job-site consumers."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    regions: tuple[ResidentialRegion, ...]
    relationships: tuple[DerivedRegionRelationship, ...]


def compile_region_tree(tree: ResidentialRegionTree) -> CompiledResidentialRegionTree:
    """Validate containment and derive adjacency, visibility, and connectivity."""
    _require_region_ordered(tree.regions)
    _require_connection_ordered(tree.connections)
    by_id = {item.region_id: item for item in tree.regions}
    if len(by_id) != len(tree.regions):
        raise RegionTreeError(
            RegionTreeReason.DUPLICATE_REGION, (item.region_id for item in tree.regions)
        )
    if tree.root_region_id not in by_id:
        raise RegionTreeError(RegionTreeReason.MISSING_ROOT, (tree.root_region_id,))
    if by_id[tree.root_region_id].parent_region_id is not None:
        raise RegionTreeError(RegionTreeReason.CYCLE, (tree.root_region_id,))
    children: dict[str, list[str]] = {identifier: [] for identifier in by_id}
    for region in tree.regions:
        if not _valid_polygon(region.polygon):
            raise RegionTreeError(RegionTreeReason.INVALID_POLYGON, (region.region_id,))
        if region.region_id == tree.root_region_id:
            continue
        if region.parent_region_id not in by_id:
            raise RegionTreeError(
                RegionTreeReason.MISSING_PARENT,
                (region.region_id, str(region.parent_region_id)),
            )
        children[region.parent_region_id].append(region.region_id)
        parent = by_id[region.parent_region_id]
        if not _polygon_within_parent(region.polygon, parent.polygon):
            raise RegionTreeError(
                RegionTreeReason.OUTSIDE_PARENT, (region.region_id, parent.region_id)
            )
    _require_acyclic(tree.root_region_id, children)
    for parent_id, child_ids in children.items():
        for index, first_id in enumerate(child_ids):
            for second_id in child_ids[index + 1 :]:
                first, second = by_id[first_id], by_id[second_id]
                if _positive_overlap(
                    first.polygon, second.polygon
                ) and tree.capability_manifest.forbids_overlap(first.use, second.use):
                    raise RegionTreeError(
                        RegionTreeReason.FORBIDDEN_OVERLAP,
                        (parent_id, first_id, second_id),
                    )
    connection_by_pair: dict[tuple[str, str], list[DeliberateRegionConnection]] = {}
    for connection in tree.connections:
        source, target = (
            by_id.get(connection.source_region_id),
            by_id.get(connection.target_region_id),
        )
        if source is None or target is None:
            raise RegionTreeError(
                RegionTreeReason.INVALID_CONNECTION_REFERENCE,
                (
                    connection.connection_id,
                    connection.source_region_id,
                    connection.target_region_id,
                ),
            )
        if (
            connection.source_anchor_id not in source.anchor_ids
            or connection.target_anchor_id not in target.anchor_ids
        ):
            reason = (
                RegionTreeReason.DISCONNECTED_REQUIRED_ANCHOR
                if connection.required
                else RegionTreeReason.INVALID_CONNECTION_REFERENCE
            )
            raise RegionTreeError(
                reason,
                (
                    connection.connection_id,
                    connection.source_anchor_id,
                    connection.target_anchor_id,
                ),
            )
        pair = (
            (source.region_id, target.region_id)
            if source.region_id < target.region_id
            else (target.region_id, source.region_id)
        )
        connection_by_pair.setdefault(pair, []).append(connection)
    relationships: list[DerivedRegionRelationship] = []
    ordered = tuple(sorted(tree.regions, key=lambda item: item.region_id))
    for index, first in enumerate(ordered):
        for second in ordered[index + 1 :]:
            shared = _shared_job_site_edge_length(first.polygon, second.polygon)
            adjacent = shared > 1.0e-6
            pair_connections = tuple(
                connection_by_pair.get((first.region_id, second.region_id), ())
            )
            elevation_connected = first.elevation_band.overlaps(second.elevation_band)
            explicit_connected = any(
                item.permits_traversal for item in pair_connections
            )
            connected = (
                adjacent
                and elevation_connected
                and first.traversable
                and second.traversable
            ) or explicit_connected
            visible = adjacent and not any(
                item.blocks_visibility for item in pair_connections
            )
            relationships.append(
                DerivedRegionRelationship(
                    first_region_id=first.region_id,
                    second_region_id=second.region_id,
                    shared_job_site_edge_m=shared,
                    adjacent=adjacent,
                    visible=visible,
                    connected=connected,
                    deliberate_connection_ids=tuple(
                        item.connection_id for item in pair_connections
                    ),
                )
            )
    return CompiledResidentialRegionTree(
        regions=ordered, relationships=tuple(relationships)
    )


def _require_region_ordered(regions: tuple[ResidentialRegion, ...]) -> None:
    identifiers = tuple(item.region_id for item in regions)
    if identifiers != tuple(sorted(identifiers)):
        raise RegionTreeError(RegionTreeReason.UNSTABLE_ORDERING, ("region",))


def _require_connection_ordered(
    connections: tuple[DeliberateRegionConnection, ...],
) -> None:
    identifiers = tuple(item.connection_id for item in connections)
    if identifiers != tuple(sorted(identifiers)):
        raise RegionTreeError(RegionTreeReason.UNSTABLE_ORDERING, ("connection",))


def _require_acyclic(root_id: str, children: dict[str, list[str]]) -> None:
    visited: set[str] = set()
    visiting: set[str] = set()

    def visit(identifier: str) -> None:
        if identifier in visiting:
            raise RegionTreeError(RegionTreeReason.CYCLE, (identifier,))
        if identifier in visited:
            return
        visiting.add(identifier)
        for child_id in children[identifier]:
            visit(child_id)
        visiting.remove(identifier)
        visited.add(identifier)

    visit(root_id)
    if len(visited) != len(children):
        raise RegionTreeError(
            RegionTreeReason.CYCLE, tuple(sorted(set(children) - visited))
        )


def _valid_polygon(polygon: Polygon2D) -> bool:
    vertices = polygon.vertices
    return (
        len(vertices) >= 3
        and abs(
            sum(
                first.x_m * second.y_m - second.x_m * first.y_m
                for first, second in zip(vertices, (*vertices[1:], vertices[0]))
            )
        )
        > 1.0e-9
    )


def _point_in_polygon(
    point: Point2D, polygon: Polygon2D, *, include_edge: bool
) -> bool:
    crossings = 0
    vertices = polygon.vertices
    for first, second in zip(vertices, (*vertices[1:], vertices[0])):
        if include_edge and _on_segment(point, first, second):
            return True
        if (first.y_m > point.y_m) != (second.y_m > point.y_m):
            x_at_y = (second.x_m - first.x_m) * (point.y_m - first.y_m) / (
                second.y_m - first.y_m
            ) + first.x_m
            if point.x_m < x_at_y:
                crossings += 1
    return crossings % 2 == 1


def _positive_overlap(first: Polygon2D, second: Polygon2D) -> bool:
    return any(
        _point_in_polygon(point, second, include_edge=False) for point in first.vertices
    ) or any(
        _point_in_polygon(point, first, include_edge=False) for point in second.vertices
    )


def _polygon_within_parent(child: Polygon2D, parent: Polygon2D) -> bool:
    """Require every child edge to remain inside a possibly concave parent.

    Vertex-only checks admit a chord which leaves an L-shaped parent and later
    creates an invalid job-site mounting surface.  Splitting each child edge at
    parent-edge crossings proves containment from every open subsegment midpoint.
    """
    return all(
        _segment_within_parent(start, end, parent) for start, end in _edges(child)
    )


def _segment_within_parent(start: Point2D, end: Point2D, parent: Polygon2D) -> bool:
    parameters = {0.0, 1.0}
    for parent_edge_start, parent_edge_end in _edges(parent):
        parameters.update(
            _segment_intersection_parameters(
                start, end, parent_edge_start, parent_edge_end
            )
        )
    ordered = tuple(sorted(parameters))
    return all(
        _point_in_polygon(
            Point2D(
                x_m=start.x_m + (end.x_m - start.x_m) * ((low + high) / 2.0),
                y_m=start.y_m + (end.y_m - start.y_m) * ((low + high) / 2.0),
            ),
            parent,
            include_edge=True,
        )
        for low, high in zip(ordered, ordered[1:])
        if high - low > 1.0e-9
    )


def _segment_intersection_parameters(
    start: Point2D,
    end: Point2D,
    parent_edge_start: Point2D,
    parent_edge_end: Point2D,
) -> tuple[float, ...]:
    """Return child-segment parameters at non-collinear parent-edge crossings."""
    dx, dy = end.x_m - start.x_m, end.y_m - start.y_m
    bx, by = (
        parent_edge_end.x_m - parent_edge_start.x_m,
        parent_edge_end.y_m - parent_edge_start.y_m,
    )
    cross_product = dx * by - dy * bx
    if abs(cross_product) <= 1.0e-12:
        return ()
    offset_x, offset_y = (
        parent_edge_start.x_m - start.x_m,
        parent_edge_start.y_m - start.y_m,
    )
    child_parameter = (offset_x * by - offset_y * bx) / cross_product
    parent_edge_parameter = (offset_x * dy - offset_y * dx) / cross_product
    if (
        -1.0e-9 <= child_parameter <= 1.0 + 1.0e-9
        and -1.0e-9 <= parent_edge_parameter <= 1.0 + 1.0e-9
    ):
        return (max(0.0, min(1.0, child_parameter)),)
    return ()


def _shared_job_site_edge_length(first: Polygon2D, second: Polygon2D) -> float:
    length = 0.0
    for first_start, first_end in _edges(first):
        for second_start, second_end in _edges(second):
            if _collinear(first_start, first_end, second_start) and _collinear(
                first_start, first_end, second_end
            ):
                length += _collinear_overlap(
                    first_start, first_end, second_start, second_end
                )
    return length


def _edges(polygon: Polygon2D) -> tuple[tuple[Point2D, Point2D], ...]:
    return tuple(zip(polygon.vertices, (*polygon.vertices[1:], polygon.vertices[0])))


def _collinear(first: Point2D, second: Point2D, point: Point2D) -> bool:
    return isclose(
        (second.x_m - first.x_m) * (point.y_m - first.y_m)
        - (second.y_m - first.y_m) * (point.x_m - first.x_m),
        0.0,
        abs_tol=1.0e-8,
    )


def _collinear_overlap(
    first_start: Point2D, first_end: Point2D, second_start: Point2D, second_end: Point2D
) -> float:
    dx, dy = first_end.x_m - first_start.x_m, first_end.y_m - first_start.y_m
    length = (dx * dx + dy * dy) ** 0.5
    if length <= 1.0e-12:
        return 0.0

    def project(point: Point2D) -> float:
        return (
            (point.x_m - first_start.x_m) * dx + (point.y_m - first_start.y_m) * dy
        ) / length

    low = max(0.0, min(project(second_start), project(second_end)))
    high = min(length, max(project(second_start), project(second_end)))
    return max(0.0, high - low)


def _on_segment(point: Point2D, first: Point2D, second: Point2D) -> bool:
    return (
        _collinear(first, second, point)
        and min(first.x_m, second.x_m) - 1.0e-8
        <= point.x_m
        <= max(first.x_m, second.x_m) + 1.0e-8
        and min(first.y_m, second.y_m) - 1.0e-8
        <= point.y_m
        <= max(first.y_m, second.y_m) + 1.0e-8
    )
