"""Decode-once placement of repeated imported runtime meshes."""
# pyright: reportMissingTypeStubs=false

from __future__ import annotations

import os
from functools import lru_cache
from math import radians
from pathlib import Path

import numpy as np
import trimesh


@lru_cache(maxsize=16)
def _runtime_mesh_templates(path: str, modified_ns: int) -> tuple[trimesh.Trimesh, ...]:
    """Decode one immutable runtime mesh template per file revision.

    Genesis 1.2.2 caches Trimesh-backed formats but its GLB importer decodes the
    file for every ``gs.morphs.Mesh``. Runtime instance batches therefore cross
    the file boundary once here and copy only the already-decoded geometry.
    """
    del modified_ns
    loaded = trimesh.load(path, force="scene", process=False)
    if not isinstance(loaded, trimesh.Scene) or not loaded.geometry:
        raise ValueError(f"RUNTIME_ASSET_BATCH_GEOMETRY_MISSING:{path}")
    templates: list[trimesh.Trimesh] = []
    for node_name in loaded.graph.nodes_geometry:
        transform, geometry_name = loaded.graph[node_name]
        geometry = loaded.geometry[geometry_name]
        if not isinstance(geometry, trimesh.Trimesh):
            raise ValueError(f"RUNTIME_ASSET_BATCH_GEOMETRY_UNSUPPORTED:{path}")
        template = geometry.copy()
        template.apply_transform(transform)
        templates.append(template)
    return tuple(templates)


def runtime_mesh_instances(
    path: Path,
    poses: tuple[tuple[tuple[float, float, float], tuple[float, float, float]], ...],
) -> tuple[trimesh.Trimesh, ...]:
    """Place repeated GLB geometry in Genesis's Z-up world without re-decoding."""
    templates = _runtime_mesh_templates(str(path), os.stat(path).st_mtime_ns)
    # glTF is Y-up. Genesis's GLB importer uses the same (x, y, z) ->
    # (x, -z, y) conversion before applying the authored world pose.
    y_up_to_z_up = np.array(
        (
            (1.0, 0.0, 0.0, 0.0),
            (0.0, 0.0, -1.0, 0.0),
            (0.0, 1.0, 0.0, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        )
    )
    instances: list[trimesh.Trimesh] = []
    for position, euler in poses:
        world = trimesh.transformations.euler_matrix(
            *(radians(value) for value in euler), axes="sxyz"
        )
        world[:3, 3] = position
        for template in templates:
            instance = template.copy()
            instance.apply_transform(y_up_to_z_up)
            instance.apply_transform(world)
            instances.append(instance)
    return tuple(instances)
