"""Exact O4 complex-pane boundaries reaching cleaning policy input."""

import pytest

from robot_cleaner.policy.features.cleaning.complex_glazing import (
    ComplexPaneDisposition,
    complex_pane_disposition,
    exact_complex_pane_boundary,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import SceneObject


def test_o4_polygon_and_gable_panes_keep_exact_boundaries_transforms_and_normals() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(101, "dublin-reference-13")
    by_id = {item.semantic_id: item for item in scene.objects}

    arch = exact_complex_pane_boundary(by_id["house.window.complex.arch.pane"])
    gable = exact_complex_pane_boundary(by_id["house.window.gable.front.pane.triangle"])

    assert len(arch.vertices) == 9
    assert (
        arch.transform.translation.x_m
        == by_id["house.window.complex.arch.pane"].geometry.center_x_m
    )
    assert arch.outward_normal.y_m == -1.0
    assert len(gable.vertices) == 3
    assert complex_pane_disposition(by_id["house.window.complex.arch.pane"]) is (
        ComplexPaneDisposition.MANUAL_EXACT_BOUNDARY_REQUIRED
    )


def test_o4_unsupported_complex_pane_never_falls_back_to_a_rectangle() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-reference-13")
    pane = next(
        item for item in scene.objects if item.semantic_id.endswith("arch.pane")
    )
    unsupported = pane.model_copy(
        update={
            "geometry": BoxGeometry(
                center_x_m=1.0,
                center_y_m=1.0,
                center_z_m=1.0,
                size_x_m=1.0,
                size_y_m=0.04,
                size_z_m=1.0,
            )
        }
    )

    assert isinstance(unsupported, SceneObject)
    with pytest.raises(ValueError, match="O4_UNSUPPORTED_COMPLEX_PANE_GEOMETRY"):
        exact_complex_pane_boundary(unsupported)
