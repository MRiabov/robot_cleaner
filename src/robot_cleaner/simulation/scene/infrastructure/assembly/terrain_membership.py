"""Declare which scene objects are regions of the one terrain height field.

[Terrain ADR 03](../../../../../docs/simulation/scene/features/terrain/ADR.md)
makes the scene the authority: a scene object says whether its visible top
face is a region of the height field, and every consumer reads that field.
This module
is the single place the generator applies the rule, so the exporter, the backend
loader, and the MuJoCo builder cannot drift into three different answers.
"""

from collections.abc import Iterable

from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.models import SceneObject, SceneObjectType

# Finishes that are painted onto the ground: the terrain sample is their only
# face. Steps, kerbs, patios, decking, and edging stay solid structures even
# when their terrain class reuses a ground family.
TERRAIN_REGION_KINDS = frozenset(
    {
        SceneObjectType.ROAD,
        SceneObjectType.FOOTPATH,
        SceneObjectType.PATH,
        SceneObjectType.DRIVEWAY,
        SceneObjectType.LAWN,
        SceneObjectType.GRAVEL,
    }
)

# A ground-family class is not enough: a kerb is a raised edge and a drain is a
# recessed metal grate. Both keep their own collision volume.
_STRUCTURAL_TAGS = frozenset(
    {"kerb", "drain", "step", "edging", "railing", "retaining-edge", "paver"}
)

# A ground-family class can still name a built element. A paver course, a door
# landing, and a stair tread are structures laid on the ground, not the ground's
# own face.
_STRUCTURAL_ID_PARTS = ("paver", "landing", "step", "stair", "edging")

# Regions the grammar names explicitly, regardless of their class.
_TERRAIN_REGION_PREFIXES = ("terrain.",)
_TERRAIN_REGION_IDS = frozenset(
    {
        "garden.bed",
        "garden.rear-ground",
        "access.side-passage",
    }
)


def is_terrain_region(item: SceneObject) -> bool:
    """Return whether a scene object's top face is the height field itself."""
    if item.semantic_id in _TERRAIN_REGION_IDS:
        return True
    if item.semantic_id.startswith(_TERRAIN_REGION_PREFIXES):
        return True
    if item.scene_object_type not in TERRAIN_REGION_KINDS:
        return False
    if _STRUCTURAL_TAGS & set(item.tags):
        return False
    return not any(part in item.semantic_id for part in _STRUCTURAL_ID_PARTS)


def declare_terrain_membership(
    objects: Iterable[SceneObject],
) -> tuple[SceneObject, ...]:
    """Return the objects with terrain membership declared once, by the scene.

    The declaration is derived from geometry and terrain class here rather than from a
    semantic-id set in an exporter. A region must be a box: the height field is
    a sampled face, so a prism or mesh cannot be one.
    """
    declared: list[SceneObject] = []
    for item in objects:
        region = is_terrain_region(item)
        if region and not isinstance(item.geometry, BoxGeometry):
            raise ValueError(f"TERRAIN_REGION_REQUIRES_BOX:{item.semantic_id}")
        declared.append(
            item
            if item.terrain_region == region
            else item.model_copy(update={"terrain_region": region})
        )
    return tuple(declared)


def terrain_region_ids(objects: Iterable[SceneObject]) -> frozenset[str]:
    """Return the semantic ids the scene declares as height-field regions."""
    return frozenset(item.semantic_id for item in objects if item.terrain_region)
