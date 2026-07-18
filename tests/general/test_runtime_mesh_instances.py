from pathlib import Path

import numpy as np
import trimesh

from robot_cleaner.simulation.openusd import runtime_mesh_instances as instances_module


def test_runtime_mesh_instances_decode_once_and_place_glb_in_z_up(
    tmp_path: Path,
) -> None:
    source = trimesh.Trimesh(
        vertices=((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
        faces=((0, 1, 2),),
        process=False,
    )
    path = tmp_path / "blade.glb"
    path.write_bytes(trimesh.Scene(source).export(file_type="glb"))
    instances_module._runtime_mesh_templates.cache_clear()
    poses = (
        ((2.0, 3.0, 4.0), (0.0, 0.0, 0.0)),
        ((5.0, 6.0, 7.0), (0.0, 0.0, 0.0)),
    )

    first = instances_module.runtime_mesh_instances(path, poses)
    second = instances_module.runtime_mesh_instances(path, poses)

    assert instances_module._runtime_mesh_templates.cache_info().misses == 1
    assert instances_module._runtime_mesh_templates.cache_info().hits == 1
    assert len(first) == len(second) == 2
    assert np.allclose(first[0].bounds, ((2.0, 3.0, 4.0), (3.0, 3.0, 5.0)))
    assert np.allclose(first[1].bounds, ((5.0, 6.0, 7.0), (6.0, 6.0, 8.0)))
