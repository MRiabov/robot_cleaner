"""Compatibility constraints between reference features and sampled job site topology."""

from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
)


def constrain_frontage_topology(
    topology: ResidentialJobSiteTopology,
    *,
    profile_id: str,
    features: tuple[str, ...],
) -> ResidentialJobSiteTopology:
    """Preserve observed categorical relationships while dimensions still vary."""
    feature_set = set(features)
    raised_iron_terrace = (
        profile_id == "dublin-raised-basement-terrace"
        or "raised-ground-floor" in feature_set
        or "central-stair" in feature_set
    )
    wide_gated_drive = (
        bool(feature_set & {"wide-gate", "dual-drive", "decorative-piers"})
        or profile_id == "tralee-wide-gated-semi"
    )
    driveway = bool(
        feature_set
        & {
            "occupied-drive",
            "driveway-conversion",
            "side-drive",
            "dual-drive",
            "wide-gate",
            "near-front-elevation-vehicle",
        }
    ) or profile_id in {
        "dublin-occupied-shallow-drive",
        "tralee-adjacent-occupied-drives",
        "tralee-car-occluded-hardstanding",
    }
    enclosed_garden = bool(
        feature_set
        & {
            "iron-railing",
            "metal-gate",
            "narrow-gate",
            "high-wall",
            "timber-gate",
        }
    )

    if raised_iron_terrace:
        return topology.model_copy(
            update={
                "job_site_edge_variant": "LOW_WALL",
                "drive_variant": "NONE",
                "gate_variant": "FRONT",
            }
        )
    if wide_gated_drive:
        return topology.model_copy(
            update={
                "job_site_edge_variant": "LOW_WALL",
                "drive_variant": "SINGLE",
                "gate_variant": "WIDE",
            }
        )
    if driveway:
        return topology.model_copy(
            update={
                "drive_variant": "SINGLE",
                **({"gate_variant": "FRONT"} if "-reference-" in profile_id else {}),
            }
        )
    if enclosed_garden:
        return topology.model_copy(
            update={"drive_variant": "NONE", "gate_variant": "FRONT"}
        )
    return topology
