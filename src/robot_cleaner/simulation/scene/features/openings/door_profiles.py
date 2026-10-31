"""Reference-derived rectangular door-leaf profile grammar."""

from dataclasses import dataclass
from typing import Literal

from robot_cleaner.simulation.scene.infrastructure.materials import SurfaceMaterial

DoorPartRole = Literal["solid", "glazing"]
DoorProfileId = Literal["paired-upper-lights", "full-light", "narrow-side-light"]
DoorArrangementId = Literal["single-hinged", "french-pair", "sliding-patio"]


@dataclass(frozen=True)
class DoorLeafPart:
    """One non-overlapping part in a normalized door-leaf rectangle.

    Horizontal coordinates are measured from the leaf centre and vertical
    coordinates from its bottom. Fractions are converted to metric facade or
    extension-wall geometry by the owning compiler.
    """

    suffix: str
    role: DoorPartRole
    centre_u_fraction: float
    bottom_v_fraction: float
    width_fraction: float
    height_fraction: float
    material: SurfaceMaterial


@dataclass(frozen=True)
class DoorLeafProfile:
    """A complete visible leaf assembled without an opaque backing slab."""

    profile_id: DoorProfileId
    parts: tuple[DoorLeafPart, ...]

    def __post_init__(self) -> None:
        if not self.parts or self.parts[0].suffix:
            raise ValueError("DOOR_PROFILE_PRIMARY_PART_INVALID")
        if self.parts[0].role != "solid" or self.parts[0].bottom_v_fraction != 0.0:
            raise ValueError("DOOR_PROFILE_PRIMARY_PART_INVALID")
        suffixes = tuple(part.suffix for part in self.parts)
        if len(suffixes) != len(set(suffixes)):
            raise ValueError("DOOR_PROFILE_DUPLICATE_PART")
        for part in self.parts:
            if (
                part.width_fraction <= 0.0
                or part.height_fraction <= 0.0
                or abs(part.centre_u_fraction) + part.width_fraction / 2.0 > 0.5
                or part.bottom_v_fraction < 0.0
                or part.bottom_v_fraction + part.height_fraction > 1.0
            ):
                raise ValueError("DOOR_PROFILE_PART_OUTSIDE_LEAF")
        solids = tuple(part for part in self.parts if part.role == "solid")
        glazing = tuple(part for part in self.parts if part.role == "glazing")
        if not glazing:
            raise ValueError("DOOR_PROFILE_GLAZING_MISSING")
        if any(_overlaps(solid, pane) for solid in solids for pane in glazing):
            raise ValueError("DOOR_PROFILE_OPAQUE_BACKING_OVERLAPS_GLAZING")


@dataclass(frozen=True)
class DoorLeafPlacement:
    """One leaf or sliding panel inside a complete door aperture."""

    semantic_prefix: str
    centre_u_fraction: float
    width_fraction: float
    outward_offset_m: float = 0.0

    def __post_init__(self) -> None:
        if (
            self.width_fraction <= 0.0
            or abs(self.centre_u_fraction) + self.width_fraction / 2.0 > 0.5
        ):
            raise ValueError("DOOR_ARRANGEMENT_LEAF_OUTSIDE_OPENING")

    def part_suffix(self, part_suffix: str) -> str:
        if not self.semantic_prefix:
            return part_suffix
        if not part_suffix:
            return self.semantic_prefix
        return f"{self.semantic_prefix}.{part_suffix.removeprefix('leaf.')}"


@dataclass(frozen=True)
class DoorLeafArrangement:
    """One closed door opening composed from one or more visible leaves."""

    arrangement_id: DoorArrangementId
    profile: DoorLeafProfile
    leaves: tuple[DoorLeafPlacement, ...]

    def __post_init__(self) -> None:
        if not self.leaves or self.leaves[0].semantic_prefix:
            raise ValueError("DOOR_ARRANGEMENT_PRIMARY_LEAF_INVALID")
        prefixes = tuple(leaf.semantic_prefix for leaf in self.leaves)
        if len(prefixes) != len(set(prefixes)):
            raise ValueError("DOOR_ARRANGEMENT_DUPLICATE_LEAF")


def door_leaf_profile(
    facade: str, *, architecture_style: str = "irish-mixed"
) -> DoorLeafProfile:
    """Select distinct entrance, rear-garden and side-door leaf forms."""
    profile_ids: dict[str, DoorProfileId] = (
        {
            "front": "paired-upper-lights",
            "rear": "full-light",
            "east": "narrow-side-light",
        }
        if architecture_style == "irish-mixed"
        else {
            "front": "narrow-side-light",
            "rear": "paired-upper-lights",
            "east": "full-light",
        }
    )
    profile_id = profile_ids.get(facade, "full-light")
    return _PROFILES[profile_id]


def extension_door_leaf_arrangement(
    arrangement_id: DoorArrangementId,
) -> DoorLeafArrangement:
    """Resolve full-light garden access into hinged or sliding arrangements."""
    profile = _PROFILES["full-light"]
    if arrangement_id == "single-hinged":
        leaves = (DoorLeafPlacement("", 0.0, 1.0),)
    elif arrangement_id == "french-pair":
        leaves = (
            DoorLeafPlacement("", -0.25, 0.5),
            DoorLeafPlacement("leaf.east", 0.25, 0.5),
        )
    elif arrangement_id == "sliding-patio":
        # Closed sliding panels overlap slightly at the meeting rails and sit
        # on separate tracks. Neither panel is presented as open or movable.
        leaves = (
            DoorLeafPlacement("", -0.24, 0.52, -0.015),
            DoorLeafPlacement("panel.sliding", 0.24, 0.52, 0.015),
        )
    else:
        raise ValueError("DOOR_ARRANGEMENT_UNSUPPORTED")
    return DoorLeafArrangement(arrangement_id, profile, leaves)


def _part(
    suffix: str,
    role: DoorPartRole,
    centre_u_fraction: float,
    bottom_v_fraction: float,
    width_fraction: float,
    height_fraction: float,
    material: SurfaceMaterial,
) -> DoorLeafPart:
    return DoorLeafPart(
        suffix=suffix,
        role=role,
        centre_u_fraction=centre_u_fraction,
        bottom_v_fraction=bottom_v_fraction,
        width_fraction=width_fraction,
        height_fraction=height_fraction,
        material=material,
    )


def _overlaps(first: DoorLeafPart, second: DoorLeafPart) -> bool:
    first_left = first.centre_u_fraction - first.width_fraction / 2.0
    first_right = first.centre_u_fraction + first.width_fraction / 2.0
    second_left = second.centre_u_fraction - second.width_fraction / 2.0
    second_right = second.centre_u_fraction + second.width_fraction / 2.0
    tolerance = 1.0e-9
    return min(first_right, second_right) - max(
        first_left, second_left
    ) > tolerance and (
        min(
            first.bottom_v_fraction + first.height_fraction,
            second.bottom_v_fraction + second.height_fraction,
        )
        - max(first.bottom_v_fraction, second.bottom_v_fraction)
        > tolerance
    )


_TIMBER = SurfaceMaterial.TIMBER
_UPVC = SurfaceMaterial.UPVC
_GLASS = SurfaceMaterial.GLASS

_PROFILES: dict[DoorProfileId, DoorLeafProfile] = {
    "paired-upper-lights": DoorLeafProfile(
        "paired-upper-lights",
        (
            _part("", "solid", 0.0, 0.0, 1.0, 0.12, _TIMBER),
            _part("leaf.stile.west", "solid", -0.45, 0.12, 0.10, 0.88, _TIMBER),
            _part("leaf.stile.east", "solid", 0.45, 0.12, 0.10, 0.88, _TIMBER),
            _part("leaf.rail.middle", "solid", 0.0, 0.46, 0.80, 0.08, _TIMBER),
            _part("leaf.rail.top", "solid", 0.0, 0.90, 0.80, 0.10, _TIMBER),
            _part("leaf.panel.lower.west", "solid", -0.21, 0.12, 0.38, 0.34, _TIMBER),
            _part("leaf.panel.lower.east", "solid", 0.21, 0.12, 0.38, 0.34, _TIMBER),
            _part("leaf.muntin.upper", "solid", 0.0, 0.54, 0.06, 0.36, _TIMBER),
            _part("glazing", "glazing", -0.215, 0.54, 0.37, 0.36, _GLASS),
            _part("glazing.east", "glazing", 0.215, 0.54, 0.37, 0.36, _GLASS),
        ),
    ),
    "full-light": DoorLeafProfile(
        "full-light",
        (
            _part("", "solid", 0.0, 0.0, 1.0, 0.14, _UPVC),
            _part("leaf.stile.west", "solid", -0.45, 0.14, 0.10, 0.86, _UPVC),
            _part("leaf.stile.east", "solid", 0.45, 0.14, 0.10, 0.86, _UPVC),
            _part("leaf.rail.top", "solid", 0.0, 0.90, 0.80, 0.10, _UPVC),
            _part("glazing", "glazing", 0.0, 0.14, 0.80, 0.76, _GLASS),
        ),
    ),
    "narrow-side-light": DoorLeafProfile(
        "narrow-side-light",
        (
            _part("", "solid", 0.0, 0.0, 1.0, 0.12, _TIMBER),
            _part("leaf.stile.west", "solid", -0.45, 0.12, 0.10, 0.88, _TIMBER),
            _part("leaf.stile.east", "solid", 0.45, 0.12, 0.10, 0.88, _TIMBER),
            _part("leaf.rail.top", "solid", 0.0, 0.90, 0.80, 0.10, _TIMBER),
            _part("leaf.divider", "solid", 0.14, 0.12, 0.08, 0.78, _TIMBER),
            _part("leaf.panel.main", "solid", -0.155, 0.12, 0.51, 0.78, _TIMBER),
            _part("glazing", "glazing", 0.29, 0.12, 0.22, 0.78, _GLASS),
        ),
    ),
}
