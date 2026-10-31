"""Place independently protected residential side accesses."""

from __future__ import annotations

from random import Random

from robot_cleaner.simulation.environment.residential.generation.site.objects import (
    _object,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.materials import SurfaceMaterial
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialSiteTopology,
    SettlementFamily,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectKind,
)


def backyard_accesses_are_gated(
    topology: ResidentialSiteTopology, *, rural_context: bool, seed: int
) -> bool:
    """Keep dense access gated while allowing, but not forcing, rural openness."""
    rural_form = rural_context and topology.settlement_family in {
        SettlementFamily.DETACHED,
        SettlementFamily.BUNGALOW,
    }
    return not rural_form or seed % 3 != 0


def build_side_gate_objects(
    passage: SceneObject,
    house: BoxGeometry,
    topology: ResidentialSiteTopology,
    profile_id: str,
    seed: int,
    *,
    index: int,
    lot_left_local_x_m: float,
    lot_right_local_x_m: float,
) -> tuple[SceneObject, ...]:
    """Build one independent hinged side door and any fixed-width infill."""
    suffix = "" if index == 0 else ".secondary"
    gate_id = f"access.side-gate{suffix}"
    passage_bounds = passage.geometry.world_bounds
    house_bounds = house.world_bounds
    on_west = "west" in passage.tags
    # The traversable path may be deliberately narrower than the physical
    # house-to-boundary corridor.  The transverse gate assembly still has to
    # close that complete physical span; deriving it from the path alone leaves
    # an open strip on each side and makes an open leaf appear freestanding.
    opening_min_x_m = (
        lot_left_local_x_m + 0.15 if on_west else house_bounds.maximum.x_m + 0.15
    )
    opening_max_x_m = (
        house_bounds.minimum.x_m - 0.15 if on_west else lot_right_local_x_m - 0.15
    )
    usable_opening_m = opening_max_x_m - opening_min_x_m
    if usable_opening_m <= 0.0:
        return ()
    width_m = min(usable_opening_m, 1.00)
    x_m = (
        opening_max_x_m - width_m / 2.0 if on_west else opening_min_x_m + width_m / 2.0
    )
    random = Random(f"m8-o5-side-gate:{seed}:{profile_id}:{index}")
    y_m = passage_bounds.minimum.y_m + random.uniform(0.35, 0.85)
    height_m = round(random.uniform(1.78, 2.05), 2)
    result = [
        _object(
            gate_id,
            SceneObjectKind.GATE,
            InteractionRole.STATIC_COLLIDABLE,
            x_m,
            y_m,
            height_m / 2.0,
            width_m,
            0.12,
            height_m,
            SurfaceMaterial.TIMBER,
            "customer",
            tags=(
                "customer-access",
                "side-passage-gate",
                "recessed-timber-side-door",
                "gate-leaf-pattern:timber-boarded",
                "gate-family:timber-boarded-side",
                "gate-state:closed",
                f"gate-form:{topology.gate_variant}",
                "operable-hinged",
                "hinge:house-side",
                "hinge:east" if on_west else "hinge:west",
            ),
        )
    ]
    infill_min_x_m = opening_min_x_m if on_west else x_m + width_m / 2.0
    infill_max_x_m = x_m - width_m / 2.0 if on_west else opening_max_x_m
    if infill_max_x_m - infill_min_x_m > 0.18:
        result.append(
            _object(
                f"{gate_id}.fixed-panel",
                SceneObjectKind.FENCE,
                InteractionRole.STATIC_COLLIDABLE,
                (infill_min_x_m + infill_max_x_m) / 2.0,
                y_m,
                height_m / 2.0,
                infill_max_x_m - infill_min_x_m,
                0.12,
                height_m,
                SurfaceMaterial.TIMBER,
                "customer",
                tags=("side-passage-gate", "fixed-infill", "timber-infill"),
            )
        )
    return tuple(result)
