"""Validated aggregate inputs and kept compilation for residential scenes."""

from __future__ import annotations

from enum import StrEnum
from typing import Callable, Iterable, Mapping, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.scene.features.front_garden.aggregates import (
    GardenAggregateInput,
    GardenRegion,
)
from robot_cleaner.simulation.scene.features.house_structure.aggregates import (
    HouseAggregateInput,
    HouseStructuralMember,
)
from robot_cleaner.simulation.scene.features.imported_assets.aggregates import (
    ImportedAssetTerminal,
)
from robot_cleaner.simulation.scene.features.openings.aggregates import (
    WindowAssemblyInput,
    WindowMember,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    SceneGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.terrain_membership import (
    declare_terrain_membership,
)
from robot_cleaner.simulation.scene.models import InteractionRole, SceneObject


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


class ResidentialAggregateInput(BaseModel):
    """All aggregate roots required to compile one residential scene."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    houses: tuple[HouseAggregateInput, ...] = ()
    windows: tuple[WindowAssemblyInput, ...] = ()
    gardens: tuple[GardenAggregateInput, ...] = ()
    imported_assets: tuple[ImportedAssetTerminal, ...] = ()


class CompiledSceneObjectOriginType(StrEnum):
    """The aggregate input category that supplied a compiled scene object."""

    HOUSE_MEMBER = "HOUSE_MEMBER"
    WINDOW_MEMBER = "WINDOW_MEMBER"
    GARDEN_REGION = "GARDEN_REGION"
    IMPORTED_ASSET = "IMPORTED_ASSET"


class CompiledSceneObjectOrigin(BaseModel):
    """Stable reverse mapping from a flat scene object to its aggregate input."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    aggregate_id: str
    source_id: str
    origin_type: CompiledSceneObjectOriginType


class CompiledSceneObject(BaseModel):
    """One kept flat scene object with its authoritative shared geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: str
    geometry: SceneGeometry
    interaction_role: InteractionRole
    origin: CompiledSceneObjectOrigin


class CompiledAggregateScene(BaseModel):
    """Repeatably ordered kept scene used by later validators."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    objects: tuple[CompiledSceneObject, ...]


def compile_scene_objects(
    inputs: ResidentialAggregateInput,
    records: Iterable[SceneObject],
    *,
    shared_geometry_by_id: Mapping[str, SceneGeometry] | None = None,
) -> tuple[SceneObject, ...]:
    """Return existing semantic objects only after aggregate compilation validates them.

    The aggregate compiler owns topology, repeatable ordering, geometry and
    where each part came from.  The neutral scene object remains the sole owner
    of job and rendering metadata until its next contract revision; this bridge
    never dispatches geometry or creation behavior by semantic type.
    """
    records_tuple = tuple(records)
    compiled = compile_aggregate_scene(inputs)
    source = {entry.semantic_id: entry for entry in records_tuple}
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
    return declare_terrain_membership(
        tuple(source[item.semantic_id] for item in compiled.objects)
    )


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
                house.aggregate_id,
                members.values(),
                CompiledSceneObjectOriginType.HOUSE_MEMBER,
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
                garden.aggregate_id,
                regions.values(),
                CompiledSceneObjectOriginType.GARDEN_REGION,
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
                window.aggregate_id,
                members.values(),
                CompiledSceneObjectOriginType.WINDOW_MEMBER,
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
                origin=CompiledSceneObjectOrigin(
                    aggregate_id=asset.garden_aggregate_id,
                    source_id=asset.region_id,
                    origin_type=CompiledSceneObjectOriginType.IMPORTED_ASSET,
                ),
            )
        )

    _require_unique("semantic", [item.semantic_id for item in compiled])
    return CompiledAggregateScene(
        objects=tuple(sorted(compiled, key=lambda item: item.semantic_id))
    )


class _IdentifiedNode(Protocol):
    @property
    def semantic_id(self) -> str: ...


class _TreeNode(_IdentifiedNode, Protocol):
    @property
    def child_ids(self) -> tuple[str, ...]: ...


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
    type: CompiledSceneObjectOriginType,
) -> tuple[CompiledSceneObject, ...]:
    return tuple(
        CompiledSceneObject(
            semantic_id=node.semantic_id,
            geometry=node.geometry,
            interaction_role=node.interaction_role,
            origin=CompiledSceneObjectOrigin(
                aggregate_id=aggregate_id, source_id=node.semantic_id, origin_type=type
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
