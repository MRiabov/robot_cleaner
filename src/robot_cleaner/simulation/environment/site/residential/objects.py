"""Semantic scene-object construction shared by procedural policy modules."""

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    InteractionRole,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
)


def _object(
    semantic_id: str,
    kind: SceneObjectKind,
    role: InteractionRole,
    x_m: float,
    y_m: float,
    z_m: float,
    sx_m: float,
    sy_m: float,
    sz_m: float,
    material: SurfaceMaterial | None,
    owner: str,
    *,
    parent_id: str | None = None,
    protected: bool = False,
    reachable: bool | None = None,
    roll_deg: float = 0.0,
    pitch_deg: float = 0.0,
    yaw_deg: float = 0.0,
    tags: tuple[str, ...] = (),
) -> SceneObject:
    return SceneObject(
        semantic_id=semantic_id,
        kind=kind,
        interaction_role=role,
        geometry=BoxGeometry(
            center_x_m=x_m,
            center_y_m=y_m,
            center_z_m=z_m,
            size_x_m=sx_m,
            size_y_m=sy_m,
            size_z_m=sz_m,
            roll_deg=roll_deg,
            pitch_deg=pitch_deg,
            yaw_deg=yaw_deg,
        ),
        material=material,
        owner=owner,
        parent_id=parent_id,
        protected=protected,
        reachable=reachable,
        tags=tags,
    )
