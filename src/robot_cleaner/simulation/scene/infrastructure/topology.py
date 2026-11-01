"""Repeatable lot, settlement, street, and neighbourhood topology sampling."""

from __future__ import annotations

from enum import StrEnum
from random import Random

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D

# The rear garden is the operating area behind the house. Irish suburban rear
# gardens run from about six metres to long acreage plots; the earlier fixed
# four-metre yard could not hold the rear content or read as a garden. The
# front edge is fixed in house-local coordinates and generation.py lays the rear
# ground from it to the rear lot inset below, so a sampled depth also sizes the
# visible garden rather than only the empty lot behind it. Four depths keep the
# sampler's draw shape identical to the former fixed choice, so a seed's other
# topology fields do not re-roll when the garden changes.
REAR_GARDEN_FRONT_LOCAL_Y_M = 14.0
REAR_GARDEN_DEPTHS_M = (7.0, 9.0, 13.0, 30.0)
REAR_LOT_INSET_M = 0.2
# The house shell is built around x = 6.0 before the lot translation is
# applied; this is the minimum verge between a side wall and the lot edge.
HOUSE_LOT_SIDE_MARGIN_M = 0.4
_HOUSE_SHELL_BUILD_CENTRE_X_M = 6.0


class SettlementFamily(StrEnum):
    """Supported residential topology families, independent from reference portfolios."""

    TERRACE = "TERRACE"
    SEMI_DETACHED = "SEMI_DETACHED"
    DETACHED = "DETACHED"
    BUNGALOW = "BUNGALOW"


class StreetContextVariant(StrEnum):
    """Bounded mostly-fixed O9 neighbourhood arrangements from Irish references."""

    DUBLIN_CLOSE = "DUBLIN_CLOSE"
    DUBLIN_DISTRIBUTOR = "DUBLIN_DISTRIBUTOR"
    DUBLIN_INNER_URBAN = "DUBLIN_INNER_URBAN"
    DUBLIN_GREEN_EDGE = "DUBLIN_GREEN_EDGE"
    TRALEE_ESTATE_COURT = "TRALEE_ESTATE_COURT"
    TRALEE_GREEN_EDGE = "TRALEE_GREEN_EDGE"
    TRALEE_BUNGALOW_ESTATE = "TRALEE_BUNGALOW_ESTATE"
    TRALEE_TREE_AVENUE = "TRALEE_TREE_AVENUE"


class ResidentialJobSiteTopology(BaseModel):
    """One sampled job site topology in job site frame metres with ownership-safe context."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    settlement_family: SettlementFamily
    house_form: str
    lot_width_m: float = Field(gt=0.0)
    lot_depth_m: float = Field(gt=0.0)
    lot_origin: Point2D
    house_translation: Point2D
    front_setback_m: float = Field(ge=0.0)
    corner_condition: bool
    road_width_m: float = Field(gt=0.0)
    footpath_width_m: float = Field(gt=0.0)
    verge_width_m: float = Field(ge=0.0)
    kerb_width_m: float = Field(gt=0.0)
    neighbour_west_offset_m: float
    neighbour_east_offset_m: float
    job_site_edge_variant: str
    drive_variant: str
    gate_variant: str

    @property
    def active_lot(self) -> Polygon2D:
        return _rectangle(
            self.lot_origin.x_m,
            self.lot_origin.y_m,
            self.lot_origin.x_m + self.lot_width_m,
            self.lot_origin.y_m + self.lot_depth_m,
        )

    @property
    def stay_region(self) -> Polygon2D:
        """Inset the complete property owner lot, including side and rear access.

        The former fixed 12.2 m rear cutoff predated O6 and excluded the entire
        backyard of ordinary 19--22 m lots. It made any claimed rear route
        leave the autonomous region by construction.
        """
        return _rectangle(
            self.lot_origin.x_m + 0.6,
            self.lot_origin.y_m + 0.6,
            self.lot_origin.x_m + self.lot_width_m - 0.6,
            self.lot_origin.y_m + self.lot_depth_m - 0.6,
        )

    @property
    def no_go_regions(self) -> tuple[Polygon2D, ...]:
        """Return public and neighbour areas that autonomy must never enter."""
        road_limit = self.lot_origin.y_m - (
            self.kerb_width_m + self.verge_width_m + self.footpath_width_m
        )
        return (
            _rectangle(
                self.lot_origin.x_m - 10.0,
                road_limit - self.road_width_m,
                self.lot_origin.x_m + self.lot_width_m + 10.0,
                self.lot_origin.y_m,
            ),
            _rectangle(
                self.lot_origin.x_m - 8.0,
                self.lot_origin.y_m,
                self.lot_origin.x_m,
                self.lot_origin.y_m + self.lot_depth_m,
            ),
            _rectangle(
                self.lot_origin.x_m + self.lot_width_m,
                self.lot_origin.y_m,
                self.lot_origin.x_m + self.lot_width_m + 8.0,
                self.lot_origin.y_m + self.lot_depth_m,
            ),
        )


def fit_house_inside_lot(
    topology: ResidentialJobSiteTopology,
    house_width_m: float,
    *,
    attached_west: bool = False,
    margin_m: float = HOUSE_LOT_SIDE_MARGIN_M,
) -> ResidentialJobSiteTopology:
    """Place the house inside its lot, widening the lot if the form is wider.

    The shell is built around a fixed build centre, while the lot origin and
    width are sampled independently.  Clamping the translation after the shell
    width is known prevents a wide bungalow from overhanging its lot and
    putting a side strip under the house.

    A house that shares its west wall holds that wall as the property line, not
    a side verge: the adjoining house stands outside this lot.  The sampled
    west margin there belonged to nobody, and it put the west garden wall and
    the front wall inside the neighbour's frontage instead of closing this
    garden at the party wall.
    """
    west_margin_m = 0.0 if attached_west else margin_m
    required_width_m = house_width_m + west_margin_m + margin_m
    lot_origin_x_m = topology.lot_origin.x_m
    lot_width_m = topology.lot_width_m
    if lot_width_m < required_width_m:
        # An attached house cannot borrow its neighbour's frontage, so a narrow
        # sample grows to the east only.
        if attached_west:
            lot_width_m = required_width_m
        else:
            lot_origin_x_m -= (required_width_m - lot_width_m) / 2.0
            lot_width_m = required_width_m
    minimum_translation_x_m = (
        lot_origin_x_m
        + west_margin_m
        + house_width_m / 2.0
        - _HOUSE_SHELL_BUILD_CENTRE_X_M
    )
    maximum_translation_x_m = (
        lot_origin_x_m
        + lot_width_m
        - margin_m
        - house_width_m / 2.0
        - _HOUSE_SHELL_BUILD_CENTRE_X_M
    )
    translation_x_m = min(
        max(topology.house_translation.x_m, minimum_translation_x_m),
        maximum_translation_x_m,
    )
    if attached_west:
        # Keep the sampled east edge and start the lot at the shared wall.
        east_edge_x_m = lot_origin_x_m + lot_width_m
        lot_origin_x_m = (
            _HOUSE_SHELL_BUILD_CENTRE_X_M + translation_x_m - house_width_m / 2.0
        )
        lot_width_m = east_edge_x_m - lot_origin_x_m
    return topology.model_copy(
        update={
            "lot_origin": Point2D(x_m=lot_origin_x_m, y_m=topology.lot_origin.y_m),
            "lot_width_m": lot_width_m,
            "house_translation": Point2D(
                x_m=translation_x_m, y_m=topology.house_translation.y_m
            ),
        }
    )


def sample_residential_topology(
    seed: int, family: SettlementFamily, house_form: str
) -> ResidentialJobSiteTopology:
    """Return a reproducible independent topology sample for one settlement family."""
    random = Random(f"m8-job-site-topology:{family}:{seed}:{house_form}")
    front_setback_m = random.choice((6.8, 7.2, 7.6, 8.0))
    width_base = {
        SettlementFamily.TERRACE: 14.2,
        SettlementFamily.SEMI_DETACHED: 14.8,
        SettlementFamily.DETACHED: 15.4,
        # A multi-glazed bungalow is 14.2-14.4 m wide; a 15.0 m base lot with
        # a -0.8 m draw put the house over its own lot edge.
        SettlementFamily.BUNGALOW: 16.0,
    }[family]
    lot_width_m = width_base + random.choice((-0.8, -0.4, 0.0, 0.4, 0.8))
    # One draw, in the position the old fixed depth took, so every field after it
    # keeps the value it had before the garden gained depth variation.
    rear_garden_depth_m = random.choice(REAR_GARDEN_DEPTHS_M)
    lot_depth_m = (
        front_setback_m
        - 7.6
        + REAR_GARDEN_FRONT_LOCAL_Y_M
        + rear_garden_depth_m
        + REAR_LOT_INSET_M
    )
    lot_origin = Point2D(x_m=random.choice((-1.6, -1.2, -0.8, -0.4)), y_m=0.0)
    return ResidentialJobSiteTopology(
        settlement_family=family,
        house_form=house_form,
        lot_width_m=lot_width_m,
        lot_depth_m=lot_depth_m,
        lot_origin=lot_origin,
        house_translation=Point2D(
            x_m=random.choice((-0.3, -0.15, 0.0, 0.15, 0.3)),
            y_m=front_setback_m - 7.6,
        ),
        front_setback_m=front_setback_m,
        corner_condition=random.choice((False, False, True)),
        road_width_m=random.choice((4.5, 5.0, 5.5)),
        footpath_width_m=random.choice((1.0, 1.2, 1.5)),
        verge_width_m=random.choice((0.0, 0.3, 0.6)),
        kerb_width_m=random.choice((0.12, 0.18, 0.24)),
        neighbour_west_offset_m=lot_origin.x_m - random.choice((4.8, 5.3, 5.8)),
        neighbour_east_offset_m=lot_origin.x_m
        + lot_width_m
        + random.choice((4.8, 5.3, 5.8)),
        job_site_edge_variant=random.choice(("LOW_WALL", "HEDGE", "MIXED")),
        drive_variant=random.choice(("SINGLE", "SHARED", "NONE")),
        gate_variant=random.choice(("SIDE", "FRONT", "WIDE")),
    )


def settlement_family_for_form(house_form: str) -> SettlementFamily:
    """Map current architectural grammar forms to topology families."""
    if "bungalow" in house_form:
        return SettlementFamily.BUNGALOW
    if house_form in {
        "terrace",
        "end-terrace",
        "linked-porch",
        "linked-projection",
        "raised-basement-terrace",
    }:
        return SettlementFamily.TERRACE
    if house_form in {"semi-detached", "large-semi", "compact-semi", "paired-terrace"}:
        return SettlementFamily.SEMI_DETACHED
    return SettlementFamily.DETACHED


def _rectangle(left: float, bottom: float, right: float, top: float) -> Polygon2D:
    return Polygon2D(
        vertices=(
            Point2D(x_m=left, y_m=bottom),
            Point2D(x_m=right, y_m=bottom),
            Point2D(x_m=right, y_m=top),
            Point2D(x_m=left, y_m=top),
        )
    )
