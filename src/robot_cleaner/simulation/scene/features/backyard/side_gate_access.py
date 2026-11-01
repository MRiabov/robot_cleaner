"""Whether a residential side access is gated."""

from __future__ import annotations

from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
    SettlementFamily,
)


def backyard_accesses_are_gated(
    topology: ResidentialJobSiteTopology, *, rural_context: bool, seed: int
) -> bool:
    """Keep dense access gated while allowing, but not forcing, rural openness."""
    rural_form = rural_context and topology.settlement_family in {
        SettlementFamily.DETACHED,
        SettlementFamily.BUNGALOW,
    }
    return not rural_form or seed % 3 != 0
