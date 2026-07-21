"""Validated aggregate inputs and immutable compilation for residential scenes.

This module deliberately models ownership rather than a universal scene graph.
It is simulator-neutral: the output contains only GEO-1 geometry references and
the source provenance needed by later validation and Genesis materialization.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Callable, Iterable, Mapping, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.scene.model.geometry import SceneGeometry, TriangleMeshReference
from robot_cleaner.scene.model.residential.environment import (
    InteractionRole,
    SceneObject,
)


class AggregateCompilationReason(StrEnum):
    """Stable reasons for rejecting aggregate inputs before scene consumers run."""

    DUPLICATE_IDENTIFIER = "DUPLICATE_IDENTIFIER"
    MISSING_ROOT = "MISSING_ROOT"
    MISSING_PARENT = "MISSING_PARENT"
    MULTIPLE_OWNERS = "MULTIPLE_OWNERS"
    CYCLE = "CYCLE"
    INVALID_CROSS_AGGREGATE_REFERENCE = "INVALID_CROSS_AGGREGATE_REFERENCE"
    INVALID_WINDOW_REFERENCE = "INVALID_WINDOW_REFERENCE"
    WINDOW_GRAPH_TOO_LARGE = "WINDOW_GRAPH_TOO_LARGE"
    INVALID_ASSET_REFERENCE = "INVALID_ASSET_REFERENCE"
    UNSTABLE_ORDERING = "UNSTABLE_ORDERING"


class AggregateCompilationError(ValueError):
    """A named, machine-readable compilation failure with affected identifiers."""

    def __init__(
        self, reason: AggregateCompilationReason, involved_ids: Iterable[str]
    ) -> None:
        self.reason = reason
        self.involved_ids = tuple(sorted(involved_ids))
        super().__init__(f"{reason}: {', '.join(self.involved_ids)}")


class HouseStructuralMember(BaseModel):
    """One structural member in a single-parent house ownership tree."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    geometry: SceneGeometry
    child_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE


class HouseAggregateInput(BaseModel):
    """Rooted structural tree for one house aggregate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    aggregate_id: Annotated[str, Field(min_length=1)]
    root_member_id: Annotated[str, Field(min_length=1)]
    members: tuple[HouseStructuralMember, ...]


class WindowMember(BaseModel):
    """A bounded local window-assembly member, such as a frame or pane."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    geometry: SceneGeometry
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE


class WindowMemberLink(BaseModel):
    """An aggregate-local relation between two window members."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    source_member_id: Annotated[str, Field(min_length=1)]
    target_member_id: Annotated[str, Field(min_length=1)]


class WindowAssemblyInput(BaseModel):
    """Bounded graph attached to one explicit structural house member."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    aggregate_id: Annotated[str, Field(min_length=1)]
    house_aggregate_id: Annotated[str, Field(min_length=1)]
    host_member_id: Annotated[str, Field(min_length=1)]
    members: tuple[WindowMember, ...]
    links: tuple[WindowMemberLink, ...] = ()
    maximum_members: Annotated[int, Field(ge=1, le=64)] = 32
    maximum_links: Annotated[int, Field(ge=0, le=256)] = 96


class GardenRegion(BaseModel):
    """A region in the rooted garden/site containment tree."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    geometry: SceneGeometry
    child_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE


class GardenAggregateInput(BaseModel):
    """Rooted containment tree for a garden or site area."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    aggregate_id: Annotated[str, Field(min_length=1)]
    root_region_id: Annotated[str, Field(min_length=1)]
    regions: tuple[GardenRegion, ...]


class ImportedAssetLeaf(BaseModel):
    """Opaque catalog leaf; its mesh and local bounds are data, not Python classes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    garden_aggregate_id: Annotated[str, Field(min_length=1)]
    region_id: Annotated[str, Field(min_length=1)]
    asset_catalog_id: Annotated[str, Field(min_length=1)]
    geometry: TriangleMeshReference
    interaction_role: InteractionRole = InteractionRole.STATIC_COLLIDABLE


class ResidentialAggregateInput(BaseModel):
    """All aggregate roots required to compile one residential scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    houses: tuple[HouseAggregateInput, ...] = ()
    windows: tuple[WindowAssemblyInput, ...] = ()
    gardens: tuple[GardenAggregateInput, ...] = ()
    imported_assets: tuple[ImportedAssetLeaf, ...] = ()


class ProvenanceKind(StrEnum):
    """The aggregate input category that supplied a compiled object."""

    HOUSE_MEMBER = "HOUSE_MEMBER"
    WINDOW_MEMBER = "WINDOW_MEMBER"
    GARDEN_REGION = "GARDEN_REGION"
    IMPORTED_ASSET = "IMPORTED_ASSET"


class CompiledObjectProvenance(BaseModel):
    """Stable reverse mapping from a flat object to its aggregate input."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    aggregate_id: str
    source_id: str
    kind: ProvenanceKind


class CompiledSceneObject(BaseModel):
    """One immutable flat-scene object with its authoritative shared geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: str
    geometry: SceneGeometry
    interaction_role: InteractionRole
    provenance: CompiledObjectProvenance


class CompiledAggregateScene(BaseModel):
    """Deterministically ordered immutable scene used by later validators."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    objects: tuple[CompiledSceneObject, ...]


def compile_scene_objects(
    inputs: ResidentialAggregateInput,
    records: Iterable[SceneObject],
    *,
    shared_geometry_by_id: Mapping[str, SceneGeometry] | None = None,
) -> tuple[SceneObject, ...]:
    """Return existing semantic records only after aggregate compilation validates them.

    The aggregate compiler owns topology, deterministic ordering, geometry and
    provenance.  The neutral scene record remains the sole owner of task and
    rendering metadata until its next contract revision; this bridge never
    dispatches geometry or materialization behavior by semantic kind.
    """
    records_tuple = tuple(records)
    compiled = compile_aggregate_scene(inputs)
    source = {record.semantic_id: record for record in records_tuple}
    if len(source) != len(records_tuple):
        raise AggregateCompilationError(
            AggregateCompilationReason.DUPLICATE_IDENTIFIER, source
        )
    if set(source) != {item.semantic_id for item in compiled.objects}:
        missing = set(source) ^ {item.semantic_id for item in compiled.objects}
        raise AggregateCompilationError(
            AggregateCompilationReason.INVALID_CROSS_AGGREGATE_REFERENCE, missing
        )
    if shared_geometry_by_id is not None and set(shared_geometry_by_id) != set(source):
        missing = set(source) ^ set(shared_geometry_by_id)
        raise AggregateCompilationError(
            AggregateCompilationReason.INVALID_CROSS_AGGREGATE_REFERENCE, missing
        )
    for item in compiled.objects:
        source_geometry = (
            source[item.semantic_id].geometry.shared_geometry
            if shared_geometry_by_id is None
            else shared_geometry_by_id[item.semantic_id]
        )
        if source_geometry is not item.geometry and source_geometry != item.geometry:
            raise AggregateCompilationError(
                AggregateCompilationReason.INVALID_CROSS_AGGREGATE_REFERENCE,
                (item.semantic_id,),
            )
    return tuple(source[item.semantic_id] for item in compiled.objects)


def compile_aggregate_scene(
    inputs: ResidentialAggregateInput,
) -> CompiledAggregateScene:
    """Validate restricted aggregate relationships and flatten them deterministically."""
    _require_sorted("house aggregate", inputs.houses, lambda item: item.aggregate_id)
    _require_sorted("window aggregate", inputs.windows, lambda item: item.aggregate_id)
    _require_sorted("garden aggregate", inputs.gardens, lambda item: item.aggregate_id)
    _require_sorted(
        "imported asset", inputs.imported_assets, lambda item: item.semantic_id
    )
    _require_unique(
        "aggregate",
        [
            item.aggregate_id
            for item in (*inputs.houses, *inputs.windows, *inputs.gardens)
        ],
    )

    house_members: dict[str, set[str]] = {}
    compiled: list[CompiledSceneObject] = []
    for house in inputs.houses:
        members = _validate_tree(
            house.aggregate_id, house.root_member_id, house.members, "member"
        )
        house_members[house.aggregate_id] = set(members)
        compiled.extend(
            _compiled_objects(
                house.aggregate_id, members.values(), ProvenanceKind.HOUSE_MEMBER
            )
        )

    garden_regions: dict[str, set[str]] = {}
    for garden in inputs.gardens:
        regions = _validate_tree(
            garden.aggregate_id, garden.root_region_id, garden.regions, "region"
        )
        garden_regions[garden.aggregate_id] = set(regions)
        compiled.extend(
            _compiled_objects(
                garden.aggregate_id, regions.values(), ProvenanceKind.GARDEN_REGION
            )
        )

    for window in inputs.windows:
        if window.house_aggregate_id not in house_members or (
            window.host_member_id
            not in house_members.get(window.house_aggregate_id, set())
        ):
            raise AggregateCompilationError(
                AggregateCompilationReason.INVALID_CROSS_AGGREGATE_REFERENCE,
                (window.aggregate_id, window.house_aggregate_id, window.host_member_id),
            )
        if (
            len(window.members) > window.maximum_members
            or len(window.links) > window.maximum_links
        ):
            raise AggregateCompilationError(
                AggregateCompilationReason.WINDOW_GRAPH_TOO_LARGE,
                (window.aggregate_id,),
            )
        _require_sorted("window member", window.members, lambda item: item.semantic_id)
        members = _unique_by_id("window member", window.members)
        for link in window.links:
            if (
                link.source_member_id not in members
                or link.target_member_id not in members
            ):
                raise AggregateCompilationError(
                    AggregateCompilationReason.INVALID_WINDOW_REFERENCE,
                    (window.aggregate_id, link.source_member_id, link.target_member_id),
                )
        compiled.extend(
            _compiled_objects(
                window.aggregate_id, members.values(), ProvenanceKind.WINDOW_MEMBER
            )
        )

    for asset in inputs.imported_assets:
        if (
            asset.garden_aggregate_id not in garden_regions
            or asset.region_id
            not in garden_regions.get(asset.garden_aggregate_id, set())
        ):
            raise AggregateCompilationError(
                AggregateCompilationReason.INVALID_CROSS_AGGREGATE_REFERENCE,
                (asset.semantic_id, asset.garden_aggregate_id, asset.region_id),
            )
        if asset.geometry.mesh_id != asset.asset_catalog_id:
            raise AggregateCompilationError(
                AggregateCompilationReason.INVALID_ASSET_REFERENCE,
                (asset.semantic_id, asset.asset_catalog_id, asset.geometry.mesh_id),
            )
        compiled.append(
            CompiledSceneObject(
                semantic_id=asset.semantic_id,
                geometry=asset.geometry,
                interaction_role=asset.interaction_role,
                provenance=CompiledObjectProvenance(
                    aggregate_id=asset.garden_aggregate_id,
                    source_id=asset.region_id,
                    kind=ProvenanceKind.IMPORTED_ASSET,
                ),
            )
        )

    _require_unique("semantic", [item.semantic_id for item in compiled])
    return CompiledAggregateScene(
        objects=tuple(sorted(compiled, key=lambda item: item.semantic_id))
    )


class _IdentifiedNode(Protocol):
    semantic_id: str


class _TreeNode(_IdentifiedNode, Protocol):
    child_ids: tuple[str, ...]


TreeNodeT = TypeVar("TreeNodeT", bound=_TreeNode)


def _validate_tree(
    aggregate_id: str,
    root_id: str,
    nodes: tuple[TreeNodeT, ...],
    label: str,
) -> dict[str, TreeNodeT]:
    _require_sorted(label, nodes, lambda item: item.semantic_id)
    by_id = _unique_by_id(label, nodes)
    if root_id not in by_id:
        raise AggregateCompilationError(
            AggregateCompilationReason.MISSING_ROOT, (aggregate_id, root_id)
        )
    owners = {identifier: 0 for identifier in by_id}
    for node in by_id.values():
        for child_id in node.child_ids:
            if child_id not in by_id:
                raise AggregateCompilationError(
                    AggregateCompilationReason.MISSING_PARENT,
                    (aggregate_id, node.semantic_id, child_id),
                )
            owners[child_id] += 1
    if owners[root_id] != 0:
        raise AggregateCompilationError(
            AggregateCompilationReason.CYCLE, (aggregate_id, root_id)
        )
    invalid = [
        identifier
        for identifier, owner_count in owners.items()
        if identifier != root_id and owner_count == 0
    ]
    if invalid:
        raise AggregateCompilationError(
            AggregateCompilationReason.MISSING_PARENT, (aggregate_id, *invalid)
        )
    multiple = [
        identifier for identifier, owner_count in owners.items() if owner_count > 1
    ]
    if multiple:
        raise AggregateCompilationError(
            AggregateCompilationReason.MULTIPLE_OWNERS, (aggregate_id, *multiple)
        )
    _require_acyclic(aggregate_id, root_id, by_id)
    return by_id


def _require_acyclic(
    aggregate_id: str,
    root_id: str,
    nodes: Mapping[str, _TreeNode],
) -> None:
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(identifier: str) -> None:
        if identifier in visiting:
            raise AggregateCompilationError(
                AggregateCompilationReason.CYCLE, (aggregate_id, identifier)
            )
        if identifier in visited:
            return
        visiting.add(identifier)
        for child_id in nodes[identifier].child_ids:
            visit(child_id)
        visiting.remove(identifier)
        visited.add(identifier)

    visit(root_id)
    if len(visited) != len(nodes):
        remaining = sorted(set(nodes) - visited)
        raise AggregateCompilationError(
            AggregateCompilationReason.CYCLE, (aggregate_id, *remaining)
        )


def _compiled_objects(
    aggregate_id: str,
    nodes: Iterable[HouseStructuralMember | GardenRegion | WindowMember],
    kind: ProvenanceKind,
) -> tuple[CompiledSceneObject, ...]:
    return tuple(
        CompiledSceneObject(
            semantic_id=node.semantic_id,
            geometry=node.geometry,
            interaction_role=node.interaction_role,
            provenance=CompiledObjectProvenance(
                aggregate_id=aggregate_id, source_id=node.semantic_id, kind=kind
            ),
        )
        for node in nodes
    )


ItemT = TypeVar("ItemT")


def _require_sorted(
    label: str, items: Iterable[ItemT], key: Callable[[ItemT], str]
) -> None:
    ordered_items = tuple(items)
    identifiers = [key(item) for item in ordered_items]
    if identifiers != sorted(identifiers):
        raise AggregateCompilationError(
            AggregateCompilationReason.UNSTABLE_ORDERING, (label,)
        )


def _require_unique(label: str, identifiers: Iterable[str]) -> None:
    values = tuple(identifiers)
    if len(values) != len(set(values)):
        duplicates = tuple(
            identifier for identifier in values if values.count(identifier) > 1
        )
        raise AggregateCompilationError(
            AggregateCompilationReason.DUPLICATE_IDENTIFIER, (label, *duplicates)
        )


IdentifiedNodeT = TypeVar("IdentifiedNodeT", bound=_IdentifiedNode)


def _unique_by_id(
    label: str, nodes: Iterable[IdentifiedNodeT]
) -> dict[str, IdentifiedNodeT]:
    values = tuple(nodes)
    _require_unique(label, (node.semantic_id for node in values))
    return {node.semantic_id: node for node in values}
