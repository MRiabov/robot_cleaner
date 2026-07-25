#!/usr/bin/env python3
"""Isolated Blender worker for the renderer-neutral offline lifecycle.

This module intentionally imports no project package. The host and worker
exchange strict JSON matching the public offline renderer contracts.
"""

from __future__ import annotations

import hashlib
import json
import math
import resource
import struct
import sys
import time
import traceback
from pathlib import Path

import bpy
import numpy as np
import OpenImageIO as oiio
from mathutils import Matrix, Vector

OFFLINE_RENDER_SCHEMA_REVISION = "offline-render-v1"
BACKEND_ID = "blender-eevee"
_IMAGE_DIGEST_CACHE: dict[tuple[str, int, int], str] = {}
# Maximum deviation from an integer for an indexed AOV pixel to count as a crisp
# label. Antialiased boundary pixels land far from an integer and are dropped.
_INDEX_LABEL_EPSILON = 1e-3


def main() -> int:
    config = _load_config()
    if config["mode"] == "prepare":
        result = _prepare(config)
    else:
        result = _render(config)
    result_path = Path(config["result_path"])
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(
        json.dumps(result, allow_nan=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"OFFLINE_RENDER_RESULT={result_path}")
    return 0


def _load_config() -> dict[str, object]:
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if len(arguments) != 2 or arguments[0] != "--config":
        raise ValueError("BLENDER_WORKER_CONFIG_ARGUMENT_REQUIRED")
    config = json.loads(Path(arguments[1]).read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.get("mode") not in {"prepare", "render"}:
        raise ValueError("BLENDER_WORKER_CONFIG_INVALID")
    expected = (
        {"mode", "package", "prepared", "result_path", "host_invoked_at_s"}
        if config["mode"] == "prepare"
        else {
            "mode",
            "prepared",
            "request",
            "result_path",
            "host_invoked_at_s",
        }
    )
    if set(config) != expected:
        raise ValueError("BLENDER_WORKER_CONFIG_SHAPE_INVALID")
    return config


def _prepare(config: dict[str, object]) -> dict[str, object]:
    package = config["package"]
    prepared = config["prepared"]
    stage_path = str(package["stage"]["path"])
    started = time.perf_counter()
    process_startup_s = max(0.0, started - float(config["host_invoked_at_s"]))
    _clear_scene()
    import_started = time.perf_counter()
    bpy.ops.wm.usd_import(
        filepath=stage_path,
        import_cameras=False,
        import_lights=False,
        import_materials=True,
        import_meshes=True,
        import_volumes=False,
        import_shapes=True,
        import_skeletons=False,
        import_blendshapes=False,
        import_points=False,
        import_subdivision=False,
        support_scene_instancing=True,
        create_collection=False,
        read_mesh_uvs=True,
        read_mesh_colors=False,
        read_mesh_attributes=True,
        import_usd_preview=True,
        import_textures_mode="IMPORT_PACK",
        property_import_mode="ALL",
        merge_parent_xform=False,
        validate_meshes=False,
    )
    import_s = time.perf_counter() - import_started
    optimize_started = time.perf_counter()
    roots_started = time.perf_counter()
    semantic_roots = _semantic_roots(package)
    root_resolution_s = time.perf_counter() - roots_started
    uv_started = time.perf_counter()
    _ensure_missing_uvs()
    uv_s = time.perf_counter() - uv_started
    material_started = time.perf_counter()
    _bind_package_materials(package, semantic_roots)
    material_bind_s = time.perf_counter() - material_started
    sharing_started = time.perf_counter()
    image_reuse = _share_images()
    material_reuse = _share_materials()
    mesh_reuse = _share_mesh_datablocks()
    sharing_s = time.perf_counter() - sharing_started
    indexing_started = time.perf_counter()
    semantic_index, semantic_bounds = _index_semantics_and_bounds(semantic_roots)
    material_index = _assign_material_indices()
    indexing_s = time.perf_counter() - indexing_started
    scene_started = time.perf_counter()
    _configure_scene(package["lighting"])
    scene_config_s = time.perf_counter() - scene_started
    scene = bpy.context.scene
    scene["offline_render_package_digest"] = package["package_digest"]
    scene["offline_render_semantic_roots"] = json.dumps(
        {semantic_id: root.name for semantic_id, root in semantic_roots.items()},
        sort_keys=True,
    )
    scene["offline_render_semantic_index"] = json.dumps(semantic_index, sort_keys=True)
    scene["offline_render_material_index"] = json.dumps(material_index, sort_keys=True)
    optimize_s = time.perf_counter() - optimize_started
    counts = _scene_counts({**image_reuse, **material_reuse, **mesh_reuse})
    cache_path = Path(prepared["cache_path"])
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_started = time.perf_counter()
    bpy.ops.wm.save_as_mainfile(filepath=str(cache_path), compress=True)
    cache_write_s = time.perf_counter() - cache_started
    return {
        **prepared,
        "cache_sha256": _digest_file(cache_path),
        "cache_hit": False,
        "timings_s": {
            "process_startup_s": process_startup_s,
            "cold_usd_import_s": import_s,
            "preparation_s": optimize_s,
            "semantic_root_resolution_s": root_resolution_s,
            "uv_preparation_s": uv_s,
            "material_bind_s": material_bind_s,
            "datablock_sharing_s": sharing_s,
            "index_and_bounds_s": indexing_s,
            "scene_configuration_s": scene_config_s,
            "cache_write_s": cache_write_s,
            "worker_total_s": time.perf_counter() - started,
        },
        "counts": counts,
        "semantic_ids": sorted(semantic_roots),
        "semantic_bounds_m": semantic_bounds,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
    }


def _render(config: dict[str, object]) -> dict[str, object]:
    prepared = config["prepared"]
    request = config["request"]
    started = time.perf_counter()
    process_startup_s = max(0.0, started - float(config["host_invoked_at_s"]))
    # Verify the cached .blend content before opening it so a partially written
    # or corrupted cache that still carries the correct embedded digest property
    # cannot serve a stale or incomplete scene as valid.
    cache_digest = _digest_file(Path(prepared["cache_path"]))
    if cache_digest != prepared["cache_sha256"]:
        raise ValueError("BLENDER_WORKER_CACHE_DIGEST_MISMATCH")
    cache_started = time.perf_counter()
    bpy.ops.wm.open_mainfile(filepath=prepared["cache_path"], load_ui=False)
    cache_load_s = time.perf_counter() - cache_started
    scene = bpy.context.scene
    if (
        scene.get("offline_render_package_digest") != request["package_digest"]
        or prepared["package_digest"] != request["package_digest"]
    ):
        raise ValueError("BLENDER_WORKER_PACKAGE_IDENTITY_MISMATCH")
    semantic_roots = _cached_semantic_roots(scene)
    semantic_index = {
        int(key): value
        for key, value in json.loads(scene["offline_render_semantic_index"]).items()
    }
    material_index = {
        int(key): value
        for key, value in json.loads(scene["offline_render_material_index"]).items()
    }
    cameras = {item["camera_id"]: item for item in request["cameras"]}
    frames = {item["frame_id"]: item for item in request["frames"]}
    baseline = {
        semantic_id: (root.matrix_world.copy(), root.hide_render)
        for semantic_id, root in semantic_roots.items()
    }
    successes: list[dict[str, object]] = []
    failures: list[dict[str, str]] = []
    dirty_semantics: set[str] = set()
    render_started = time.perf_counter()
    for sample in request["samples"]:
        try:
            _restore_frame_state(semantic_roots, baseline, dirty_semantics)
            dirty_semantics = set()
            frame = frames[sample["frame_id"]]
            dirty_semantics = set(frame["semantic_transforms"]) | set(
                frame["semantic_visibility"]
            )
            success = _render_sample(
                sample,
                cameras[sample["camera_id"]],
                frame,
                request,
                semantic_roots,
                semantic_index,
                material_index,
            )
            successes.append(success)
        except Exception as error:
            failures.append(
                {
                    "sample_id": sample["sample_id"],
                    "code": "BACKEND_EXECUTION_FAILED",
                    "detail": (
                        f"{type(error).__name__}: {error}\n"
                        + traceback.format_exc(limit=12)
                    )[-8000:],
                }
            )
    _restore_frame_state(semantic_roots, baseline, dirty_semantics)
    timings = {
        "process_startup_s": process_startup_s,
        "cached_blend_load_s": cache_load_s,
        "sample_workload_s": time.perf_counter() - render_started,
        "worker_total_s": time.perf_counter() - started,
    }
    return {
        "schema_revision": OFFLINE_RENDER_SCHEMA_REVISION,
        "request_id": request["request_id"],
        "package_digest": request["package_digest"],
        "prepared_scene_id": prepared["prepared_scene_id"],
        "backend_id": BACKEND_ID,
        "backend_version": prepared["backend_version"],
        "worker_revision": prepared["worker_revision"],
        "requested_sample_ids": [sample["sample_id"] for sample in request["samples"]],
        "requested_passes": request["passes"],
        "successes": successes,
        "failures": failures,
        "timings_s": timings,
        "counts": {
            **_scene_counts(
                {
                    "unique_meshes": len(
                        {obj.data for obj in bpy.data.objects if obj.type == "MESH"}
                    ),
                    "reused_mesh_instances": sum(
                        obj.type == "MESH" for obj in bpy.data.objects
                    )
                    - len({obj.data for obj in bpy.data.objects if obj.type == "MESH"}),
                    "reused_materials": 0,
                    "reused_images": 0,
                }
            ),
            "scene_imports": 0,
            "camera_objects": sum(obj.type == "CAMERA" for obj in bpy.data.objects),
            "requested_samples": len(request["samples"]),
            "successful_samples": len(successes),
            "failed_samples": len(failures),
        },
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
    }


def _clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.worlds,
    ):
        for item in tuple(collection):
            if item.users == 0:
                collection.remove(item)


def _semantic_roots(package: dict[str, object]) -> dict[str, bpy.types.Object]:
    by_name = {obj.name: obj for obj in bpy.data.objects}
    by_semantic: dict[str, bpy.types.Object] = {}
    for obj in bpy.data.objects:
        semantic_id = obj.get("renderer:semantic_id") or obj.get("renderer_semantic_id")
        if isinstance(semantic_id, str):
            by_semantic[semantic_id] = obj
    result: dict[str, bpy.types.Object] = {}
    for semantic_id in package["semantic_ids"]:
        prim_name = package["semantic_prim_paths"][semantic_id].rsplit("/", 1)[-1]
        root = by_semantic.get(semantic_id, by_name.get(prim_name))
        if root is None:
            raise ValueError(f"BLENDER_WORKER_SEMANTIC_ROOT_MISSING:{semantic_id}")
        result[semantic_id] = root
    return result


def _cached_semantic_roots(
    scene: bpy.types.Scene,
) -> dict[str, bpy.types.Object]:
    root_names = json.loads(scene["offline_render_semantic_roots"])
    result = {}
    for semantic_id, name in root_names.items():
        root = bpy.data.objects.get(name)
        if root is None:
            raise ValueError(f"BLENDER_WORKER_CACHED_ROOT_MISSING:{semantic_id}")
        result[semantic_id] = root
    return result


def _ensure_missing_uvs() -> None:
    for obj in sorted(
        (item for item in bpy.data.objects if item.type == "MESH"),
        key=lambda item: item.name,
    ):
        mesh = obj.data
        if mesh.uv_layers:
            continue
        uv_layer = mesh.uv_layers.new(name="st")
        presentation_matrix = obj.matrix_world.copy()
        presentation_matrix.translation = (0.0, 0.0, 0.0)
        normal_matrix = presentation_matrix.to_3x3()
        for polygon in mesh.polygons:
            normal = normal_matrix @ polygon.normal
            dominant = max(range(3), key=lambda index: abs(normal[index]))
            for loop_index in polygon.loop_indices:
                vertex = (
                    presentation_matrix
                    @ mesh.vertices[mesh.loops[loop_index].vertex_index].co
                )
                if dominant == 0:
                    uv = (vertex.y, vertex.z)
                elif dominant == 1:
                    uv = (vertex.x, vertex.z)
                else:
                    uv = (vertex.x, vertex.y)
                uv_layer.data[loop_index].uv = uv


def _bind_package_materials(
    package: dict[str, object], roots: dict[str, bpy.types.Object]
) -> None:
    materials = {
        record["material_id"]: _create_package_material(record)
        for record in package["materials"]
    }
    for semantic_id, material_id in package["semantic_materials"].items():
        material = materials[material_id]
        for obj in _subtree(roots[semantic_id]):
            if obj.type != "MESH":
                continue
            obj.data.materials.clear()
            obj.data.materials.append(material)


def _create_package_material(record: dict[str, object]) -> bpy.types.Material:
    name = f"offline:{record['material_id']}"
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    material = bpy.data.materials.new(name)
    material["offline_render_material_id"] = record["material_id"]
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
    _set_node_input(shader, "Base Color", (*record["base_colour"], 1.0))
    _set_node_input(shader, "Roughness", float(record["roughness"]))
    _set_node_input(shader, "Metallic", float(record["metallic"]))
    is_glass = record["surface_material"] == "GLASS"
    _set_node_input(shader, "Alpha", float(record["opacity"]))
    if is_glass:
        _configure_glass_shader(shader, opacity=float(record["opacity"]))
    if float(record["emission_strength"]) > 0.0:
        _set_node_input(shader, "Emission Color", (*record["base_colour"], 1.0))
        _set_node_input(shader, "Emission Strength", float(record["emission_strength"]))
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    textures = record["textures"]
    if textures:
        uv = tree.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "st"
        mapping = tree.nodes.new("ShaderNodeMapping")
        size = record["visual_size_m"]
        mapping.inputs["Scale"].default_value = (
            1.0 / float(size[0]),
            1.0 / float(size[1]),
            1.0,
        )
        tree.links.new(uv.outputs["UV"], mapping.inputs["Vector"])
        for channel, artifact in textures.items():
            texture = tree.nodes.new("ShaderNodeTexImage")
            texture.label = channel
            texture.image = bpy.data.images.load(artifact["path"], check_existing=True)
            texture.image.colorspace_settings.name = (
                "sRGB" if channel == "diffuse" else "Non-Color"
            )
            tree.links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
            if channel == "diffuse":
                tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
            elif channel == "roughness":
                tree.links.new(texture.outputs["Color"], shader.inputs["Roughness"])
            elif channel == "normal":
                normal = tree.nodes.new("ShaderNodeNormalMap")
                normal.uv_map = "st"
                tree.links.new(texture.outputs["Color"], normal.inputs["Color"])
                tree.links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    if float(record["opacity"]) < 1.0:
        material.diffuse_color[3] = float(record["opacity"])
        # Remember the authored translucency so the render loop can restore it
        # after temporarily forcing this material opaque for the integer label
        # passes (see _render_sample / _set_translucent_materials_opaque). A
        # transparent surface cannot own a crisp integer semantic_id/material_id
        # pixel -- the AOV blends with whatever is behind it -- so the label
        # passes render this material opaque while RGB keeps the translucency.
        material["offline_render_translucent_alpha"] = float(record["opacity"])
        if hasattr(material, "surface_render_method"):
            material.surface_render_method = "BLENDED"
            material.use_transparency_overlap = False
    return material


def _translucent_materials() -> tuple[bpy.types.Material, ...]:
    """Return materials authored with sub-unit opacity (e.g. soiling films)."""
    return tuple(
        material
        for material in bpy.data.materials
        if material.get("offline_render_translucent_alpha") is not None
    )


def _set_translucent_materials_opaque(
    materials: tuple[bpy.types.Material, ...], *, opaque: bool
) -> None:
    """Force translucent materials opaque for label passes, or restore RGB alpha.

    Integer semantic_id/material_id AOVs cannot be owned by a see-through
    surface: the AOV blends with whatever is behind, so a translucent soiling
    film would leave its region mislabelled. The label passes therefore render
    these materials opaque (each fragment writes its crisp index) while the RGB
    pass restores the authored translucency so the film reads as grimy glass.
    """
    for material in materials:
        alpha = 1.0 if opaque else float(material["offline_render_translucent_alpha"])
        if material.use_nodes and material.node_tree is not None:
            for node in material.node_tree.nodes:
                if node.bl_idname == "ShaderNodeBsdfPrincipled":
                    _set_node_input(node, "Alpha", alpha)
        material.diffuse_color[3] = alpha
        # EEVEE Next has no "OPAQUE" render method enum; full opacity comes from
        # Alpha == 1.0. For the opaque label pass use DITHERED so every fragment
        # is drawn fully (no alpha edge blending into the integer AOV); for the
        # RGB pass use BLENDED so the restored translucency composites smoothly.
        if hasattr(material, "surface_render_method"):
            material.surface_render_method = "DITHERED" if opaque else "BLENDED"


def _set_node_input(
    node: bpy.types.Node, name: str, value: bool | float | tuple[float, ...]
) -> None:
    socket = node.inputs.get(name)
    if socket is not None:
        socket.default_value = value


def _share_images() -> dict[str, int]:
    canonical: dict[str, bpy.types.Image] = {}
    reused = 0
    for image in sorted(tuple(bpy.data.images), key=lambda item: item.name):
        digest = _image_digest(image)
        existing = canonical.get(digest)
        if existing is None:
            canonical[digest] = image
            continue
        for material in bpy.data.materials:
            if not material.use_nodes or material.node_tree is None:
                continue
            for node in material.node_tree.nodes:
                if hasattr(node, "image") and node.image == image:
                    node.image = existing
        reused += 1
    return {"reused_images": reused}


def _share_materials() -> dict[str, int]:
    canonical: dict[str, bpy.types.Material] = {}
    reused = 0
    for material in sorted(tuple(bpy.data.materials), key=lambda item: item.name):
        digest = _material_digest(material)
        existing = canonical.get(digest)
        if existing is None:
            canonical[digest] = material
            continue
        for mesh in bpy.data.meshes:
            for index, assigned in enumerate(mesh.materials):
                if assigned == material:
                    mesh.materials[index] = existing
        reused += 1
    return {"reused_materials": reused}


def _share_mesh_datablocks() -> dict[str, int]:
    canonical: dict[str, bpy.types.Mesh] = {}
    reused = 0
    for obj in sorted(
        (item for item in bpy.data.objects if item.type == "MESH"),
        key=lambda item: item.name,
    ):
        for slot in obj.material_slots:
            assigned = slot.material
            slot.link = "OBJECT"
            slot.material = assigned
        digest = _mesh_digest(obj.data)
        existing = canonical.get(digest)
        if existing is None:
            canonical[digest] = obj.data
            continue
        obj.data = existing
        reused += 1
    return {"unique_meshes": len(canonical), "reused_mesh_instances": reused}


def _index_semantics_and_bounds(
    roots: dict[str, bpy.types.Object],
) -> tuple[dict[int, str], dict[str, list[list[float]]]]:
    index_by_id: dict[int, str] = {}
    bounds_by_id: dict[str, list[list[float]]] = {}
    for index, (semantic_id, root) in enumerate(sorted(roots.items()), start=1):
        index_by_id[index] = semantic_id
        root["offline_render_semantic_id"] = semantic_id
        mesh_objects = tuple(obj for obj in _subtree(root) if obj.type == "MESH")
        for obj in mesh_objects:
            obj.pass_index = index
            obj["offline_render_semantic_id"] = semantic_id
            obj["offline_semantic_index"] = float(index)
        points = [
            obj.matrix_world @ Vector(corner)
            for obj in mesh_objects
            for corner in obj.bound_box
        ]
        if not points:
            raise ValueError(f"BLENDER_WORKER_SEMANTIC_GEOMETRY_MISSING:{semantic_id}")
        bounds_by_id[semantic_id] = [
            [min(point[axis] for point in points) for axis in range(3)],
            [max(point[axis] for point in points) for axis in range(3)],
        ]
    return index_by_id, dict(sorted(bounds_by_id.items()))


def _assign_material_indices() -> dict[int, str]:
    material_ids = tuple(
        sorted(
            {
                str(material.get("offline_render_material_id", material.name))
                for material in bpy.data.materials
            }
        )
    )
    index_by_id = {
        material_id: index for index, material_id in enumerate(material_ids, start=1)
    }
    for material in bpy.data.materials:
        material_id = str(material.get("offline_render_material_id", material.name))
        index = index_by_id[material_id]
        material.pass_index = index
        if material_id == "glass" or "glass" in material.name.lower():
            _configure_glass_material(material)
    return {index: material_id for material_id, index in index_by_id.items()}


def _configure_scene(lighting: dict[str, object]) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.exr_codec = "ZIP"
    # Collapse the reconstruction filter to a single pixel so the integer-indexed
    # semantic/material AOVs and the metric depth pass are written crisp instead
    # of blended across object boundaries. RGB is inspected, never compared
    # numerically across renderers, so the small loss of RGB antialiasing is an
    # accepted trade for per-pixel-usable training labels.
    scene.render.filter_size = 0.01
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.eevee.use_raytracing = False
    scene.eevee.use_shadows = True
    view_layer = scene.view_layers[0]
    view_layer.use_pass_z = True
    view_layer.use_pass_normal = True
    while view_layer.aovs:
        view_layer.aovs.remove(view_layer.aovs[0])
    for name in ("semantic_id", "material_id"):
        aov = view_layer.aovs.add()
        aov.name = name
        aov.type = "VALUE"
    _configure_material_aovs()
    _configure_world(lighting)
    _configure_glass_reflections(lighting)
    _ensure_light(
        "OfflineRenderSun",
        "SUN",
        (0.0, 0.0, 40.0),
        float(lighting["sun_energy"]),
        rotation=tuple(lighting["sun_rotation_deg"]),
        angle_deg=float(lighting["sun_angle_deg"]),
    )
    area = _ensure_light(
        "OfflineRenderArea",
        "AREA",
        tuple(lighting["area_position_m"]),
        float(lighting["area_energy"]),
    )
    area.data.shape = "DISK"
    area.data.size = float(lighting["area_size_m"])
    area.rotation_euler = (
        math.radians(18.0),
        0.0,
        math.radians(24.0),
    )
    if "OfflineRenderCamera" not in bpy.data.objects:
        camera_data = bpy.data.cameras.new("OfflineRenderCamera")
        camera = bpy.data.objects.new("OfflineRenderCamera", camera_data)
        scene.collection.objects.link(camera)
    scene.camera = bpy.data.objects["OfflineRenderCamera"]


def _configure_material_aovs() -> None:
    for material in bpy.data.materials:
        material.use_nodes = True
        tree = material.node_tree
        if tree is None:
            raise ValueError(
                f"BLENDER_WORKER_MATERIAL_NODE_TREE_MISSING:{material.name}"
            )
        semantic_attribute = tree.nodes.new("ShaderNodeAttribute")
        semantic_attribute.attribute_type = "OBJECT"
        semantic_attribute.attribute_name = "offline_semantic_index"
        semantic_aov = tree.nodes.new("ShaderNodeOutputAOV")
        semantic_aov.aov_name = "semantic_id"
        tree.links.new(semantic_attribute.outputs["Fac"], semantic_aov.inputs["Value"])
        material_value = tree.nodes.new("ShaderNodeValue")
        material_value.outputs["Value"].default_value = float(material.pass_index)
        material_aov = tree.nodes.new("ShaderNodeOutputAOV")
        material_aov.aov_name = "material_id"
        tree.links.new(material_value.outputs["Value"], material_aov.inputs["Value"])


def _configure_world(lighting: dict[str, object]) -> None:
    world = bpy.data.worlds.get("OfflineRenderWorld")
    if world is None:
        world = bpy.data.worlds.new("OfflineRenderWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputWorld")
    background = tree.nodes.new("ShaderNodeBackground")
    environment = tree.nodes.new("ShaderNodeTexEnvironment")
    image = bpy.data.images.load(
        lighting["environment_map"]["path"], check_existing=True
    )
    image.colorspace_settings.name = "sRGB"
    environment.image = image
    background.inputs["Strength"].default_value = float(
        lighting["environment_strength"]
    )
    tree.links.new(environment.outputs["Color"], background.inputs["Color"])
    tree.links.new(background.outputs["Background"], output.inputs["Surface"])
    rotation_deg = float(lighting["environment_rotation_deg"])
    if rotation_deg:
        coordinates = tree.nodes.new("ShaderNodeTexCoord")
        rotate = tree.nodes.new("ShaderNodeVectorRotate")
        rotate.rotation_type = "AXIS_ANGLE"
        rotate.inputs["Axis"].default_value = (0.0, 0.0, 1.0)
        rotate.inputs["Angle"].default_value = math.radians(rotation_deg)
        tree.links.new(coordinates.outputs["Generated"], rotate.inputs["Vector"])
        tree.links.new(rotate.outputs["Vector"], environment.inputs["Vector"])


def _configure_glass_reflections(lighting: dict[str, object]) -> None:
    sky = bpy.data.images.load(lighting["environment_map"]["path"], check_existing=True)
    sky.colorspace_settings.name = "sRGB"
    rotation_deg = float(lighting["environment_rotation_deg"])
    for material in bpy.data.materials:
        material_id = str(material.get("offline_render_material_id", material.name))
        if material_id != "glass" and "glass" not in material.name.lower():
            continue
        if not material.use_nodes or material.node_tree is None:
            continue
        tree = material.node_tree
        shader = next(
            (
                node
                for node in tree.nodes
                if node.bl_idname == "ShaderNodeBsdfPrincipled"
            ),
            None,
        )
        if shader is None:
            continue
        coordinates = tree.nodes.new("ShaderNodeTexCoord")
        environment = tree.nodes.new("ShaderNodeTexEnvironment")
        environment.image = sky
        reflection_output = coordinates.outputs["Reflection"]
        if rotation_deg:
            rotate = tree.nodes.new("ShaderNodeVectorRotate")
            rotate.rotation_type = "AXIS_ANGLE"
            rotate.inputs["Axis"].default_value = (0.0, 0.0, 1.0)
            rotate.inputs["Angle"].default_value = math.radians(rotation_deg)
            tree.links.new(reflection_output, rotate.inputs["Vector"])
            reflection_output = rotate.outputs["Vector"]
        tint = tree.nodes.new("ShaderNodeMixRGB")
        tint.blend_type = "MULTIPLY"
        tint.inputs["Fac"].default_value = 1.0
        tint.inputs["Color2"].default_value = (0.32, 0.42, 0.5, 1.0)
        tree.links.new(reflection_output, environment.inputs["Vector"])
        tree.links.new(environment.outputs["Color"], tint.inputs["Color1"])
        base_colour = shader.inputs["Base Color"]
        for link in tuple(base_colour.links):
            tree.links.remove(link)
        tree.links.new(tint.outputs["Color"], base_colour)


def _ensure_light(
    name: str,
    light_type: str,
    location: tuple[float, float, float],
    energy: float,
    *,
    rotation: tuple[float, float, float] | None = None,
    angle_deg: float | None = None,
) -> bpy.types.Object:
    existing = bpy.data.objects.get(name)
    if existing is not None:
        return existing
    data = bpy.data.lights.new(name, light_type)
    data.energy = energy
    light = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(light)
    light.location = location
    if rotation is not None:
        light.rotation_euler = tuple(math.radians(value) for value in rotation)
    if angle_deg is not None:
        data.angle = math.radians(angle_deg)
    return light


def _render_sample(
    sample: dict[str, object],
    camera_record: dict[str, object],
    frame_record: dict[str, object],
    request: dict[str, object],
    semantic_roots: dict[str, bpy.types.Object],
    semantic_index: dict[int, str],
    material_index: dict[int, str],
) -> dict[str, object]:
    target = Path(request["output_dir"]) / sample["sample_id"]
    target.mkdir(parents=True, exist_ok=True)
    for path in target.iterdir():
        if path.is_file():
            path.unlink()
    scene = bpy.context.scene
    camera = scene.camera
    camera.matrix_world = _matrix(camera_record["matrix_world"])
    camera.data.angle_y = math.radians(float(camera_record["vertical_fov_deg"]))
    camera.data.clip_start = float(camera_record["near_plane_m"])
    camera.data.clip_end = float(camera_record["far_plane_m"])
    scene.render.resolution_x = int(camera_record["resolution_px"][0])
    scene.render.resolution_y = int(camera_record["resolution_px"][1])
    scene.eevee.taa_render_samples = int(request["samples_per_pixel"])
    _apply_frame_state(frame_record, semantic_roots)
    bpy.context.view_layer.update()
    _configure_pass_outputs(target, set(request["passes"]))

    stamps: dict[str, float] = {}

    def before(_scene: bpy.types.Scene) -> None:
        stamps["pre"] = time.perf_counter()

    def after(_scene: bpy.types.Scene) -> None:
        stamps["post"] = time.perf_counter()

    passes = set(request["passes"])
    translucent = _translucent_materials()
    # A translucent surface cannot own a crisp integer label pixel: its
    # semantic_id/material_id/depth/normal AOV blends with whatever is behind it.
    # So the pass-through EXRs must be rendered with translucent materials forced
    # opaque, while RGB keeps the authored translucency. When both are requested
    # this needs two renders; RGB is rendered first because both share the same
    # compositor file outputs, so the opaque label render must write the EXRs last.
    wants_rgb = "rgb" in passes
    wants_labels = bool(passes - {"rgb"})
    split_labels = bool(translucent) and wants_rgb and wants_labels

    render_call_started = time.perf_counter()
    write_s = 0.0
    width = int(camera_record["resolution_px"][0])
    height = int(camera_record["resolution_px"][1])

    def _render_once() -> float:
        bpy.app.handlers.render_pre.append(before)
        bpy.app.handlers.render_post.append(after)
        try:
            bpy.ops.render.render(write_still=False)
        finally:
            bpy.app.handlers.render_pre.remove(before)
            bpy.app.handlers.render_post.remove(after)
        return time.perf_counter()

    def _save_rgb() -> None:
        nonlocal write_s
        rgb_path = target / "rgb.png"
        write_started = time.perf_counter()
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.color_depth = "8"
        bpy.data.images["Render Result"].save_render(str(rgb_path), scene=scene)
        write_s += time.perf_counter() - write_started

    if split_labels:
        _set_translucent_materials_opaque(translucent, opaque=False)
        _render_once()
        _save_rgb()
        _set_translucent_materials_opaque(translucent, opaque=True)
        render_returned = _render_once()
        _set_translucent_materials_opaque(translucent, opaque=False)
    elif wants_labels and translucent:
        # Label passes only (no RGB): render opaque so the EXRs are crisp, then
        # restore the authored translucency for later samples in this scene.
        _set_translucent_materials_opaque(translucent, opaque=True)
        render_returned = _render_once()
        _set_translucent_materials_opaque(translucent, opaque=False)
    else:
        render_returned = _render_once()
        if wants_rgb:
            _save_rgb()

    artifacts: list[dict[str, object]] = []
    extraction_started = time.perf_counter()
    for pass_id in request["passes"]:
        if pass_id == "rgb":
            artifacts.append(
                _artifact(
                    pass_id,
                    target / "rgb.png",
                    "image/png",
                    "uint8",
                    (height, width, 3),
                    {},
                )
            )
            continue
        path = _one_output(target, f"{pass_id}*.exr")
        index = (
            semantic_index
            if pass_id == "semantic_id"
            else material_index
            if pass_id == "material_id"
            else {}
        )
        shape = (height, width, 3) if pass_id == "normal" else (height, width)
        artifacts.append(
            _artifact(
                pass_id,
                path,
                "image/x-exr",
                "float32" if pass_id != "normal" else "float16",
                shape,
                index,
            )
        )
    extraction_s = time.perf_counter() - extraction_started
    depth_artifact = next(
        (item for item in artifacts if item["pass_id"] == "depth"), None
    )
    landmarks = (
        _depth_landmarks(
            Path(depth_artifact["path"]), float(camera_record["far_plane_m"])
        )
        if depth_artifact is not None
        else []
    )
    # A requested depth pass that yields no finite in-range landmark is a blank or
    # degenerate result, not a valid render; fail the sample closed so it is
    # accounted as a structured failure instead of a success with empty depth.
    if depth_artifact is not None and not any(value is not None for value in landmarks):
        raise ValueError("BLENDER_WORKER_DEPTH_PASS_BLANK")
    semantic_counts = _indexed_pixel_counts(artifacts, "semantic_id", semantic_index)
    material_counts = _indexed_pixel_counts(artifacts, "material_id", material_index)
    render_post = stamps.get("post", render_returned)
    return {
        "sample_id": sample["sample_id"],
        "camera_id": sample["camera_id"],
        "frame_id": sample["frame_id"],
        "camera_matrix_world": _flatten_matrix(camera.matrix_world),
        "artifacts": artifacts,
        "timings_s": {
            "render_s": max(0.0, render_post - stamps.get("pre", render_call_started)),
            "pass_extraction_s": max(0.0, extraction_s),
            "compositor_write_s": max(0.0, render_returned - render_post),
            "image_write_s": max(0.0, write_s),
        },
        "depth_landmarks_m": landmarks,
        "semantic_pixel_counts": semantic_counts,
        "material_pixel_counts": material_counts,
    }


def _configure_pass_outputs(target: Path, passes: set[str]) -> None:
    scene = bpy.context.scene
    tree = scene.compositing_node_group
    if tree is None:
        tree = bpy.data.node_groups.new("OfflineRenderCompositor", "CompositorNodeTree")
        scene.compositing_node_group = tree
    scene.use_nodes = True
    tree.nodes.clear()
    render_layers = tree.nodes.new("CompositorNodeRLayers")
    outputs = {
        "depth": ("Depth", "FLOAT", "32"),
        "normal": ("Normal", "VECTOR", "16"),
        "semantic_id": ("semantic_id", "FLOAT", "32"),
        "material_id": ("material_id", "FLOAT", "32"),
    }
    for pass_id in passes - {"rgb"}:
        socket_name, socket_type, depth = outputs[pass_id]
        output = tree.nodes.new("CompositorNodeOutputFile")
        output.directory = str(target)
        output.file_name = pass_id
        output.file_output_items.new(socket_type, pass_id)
        output.format.file_format = "OPEN_EXR_MULTILAYER"
        output.format.color_mode = "RGB"
        output.format.color_depth = depth
        output.format.exr_codec = "ZIP"
        tree.links.new(render_layers.outputs[socket_name], output.inputs[pass_id])


def _apply_frame_state(
    frame: dict[str, object], roots: dict[str, bpy.types.Object]
) -> None:
    unknown = (
        set(frame["semantic_transforms"]) | set(frame["semantic_visibility"])
    ) - set(roots)
    if unknown:
        raise ValueError(
            "BLENDER_WORKER_FRAME_SEMANTIC_UNKNOWN:" + ",".join(sorted(unknown))
        )
    for semantic_id, values in frame["semantic_transforms"].items():
        roots[semantic_id].matrix_world = _matrix(values)
    for semantic_id, visible in frame["semantic_visibility"].items():
        roots[semantic_id].hide_render = not bool(visible)


def _restore_frame_state(
    roots: dict[str, bpy.types.Object],
    baseline: dict[str, tuple[Matrix, bool]],
    semantic_ids: set[str],
) -> None:
    for semantic_id in semantic_ids:
        matrix, hidden = baseline[semantic_id]
        roots[semantic_id].matrix_world = matrix
        roots[semantic_id].hide_render = hidden


def _mesh_digest(mesh: bpy.types.Mesh) -> str:
    digest = hashlib.sha256()
    digest.update(struct.pack("!II", len(mesh.vertices), len(mesh.polygons)))
    for vertex in mesh.vertices:
        digest.update(struct.pack("!fff", *vertex.co))
    for polygon in mesh.polygons:
        digest.update(struct.pack("!I", len(polygon.vertices)))
        for index in polygon.vertices:
            digest.update(struct.pack("!I", index))
    for layer in mesh.uv_layers:
        digest.update(layer.name.encode())
        for item in layer.data:
            digest.update(struct.pack("!ff", *item.uv))
    return digest.hexdigest()


def _image_digest(image: bpy.types.Image) -> str:
    path = Path(bpy.path.abspath(image.filepath)) if image.filepath else None
    if path is not None and path.is_file():
        stat = path.stat()
        key = (str(path.resolve()), stat.st_size, stat.st_mtime_ns)
        digest = _IMAGE_DIGEST_CACHE.get(key)
        if digest is None:
            digest = _digest_file(path)
            _IMAGE_DIGEST_CACHE[key] = digest
        return digest
    if image.packed_file is not None:
        return hashlib.sha256(bytes(image.packed_file.data)).hexdigest()
    return hashlib.sha256(
        repr((image.name, tuple(image.size), image.source)).encode()
    ).hexdigest()


def _material_digest(material: bpy.types.Material) -> str:
    record: dict[str, object] = {
        "material_id": material.get("offline_render_material_id"),
        "diffuse": tuple(material.diffuse_color),
        "metallic": material.metallic,
        "roughness": material.roughness,
        "use_nodes": material.use_nodes,
    }
    if material.use_nodes and material.node_tree is not None:
        nodes = []
        for node in material.node_tree.nodes:
            inputs = []
            for item in node.inputs:
                value = getattr(item, "default_value", None)
                if hasattr(value, "__len__") and not isinstance(value, str):
                    value = tuple(float(component) for component in value)
                elif isinstance(value, int | float | str | bool) or value is None:
                    pass
                else:
                    value = repr(value)
                inputs.append((item.name, value))
            image = getattr(node, "image", None)
            nodes.append(
                (
                    node.bl_idname,
                    tuple(inputs),
                    _image_digest(image) if image is not None else None,
                )
            )
        record["nodes"] = sorted(nodes, key=repr)
        record["links"] = sorted(
            (
                link.from_node.bl_idname,
                link.from_socket.name,
                link.to_node.bl_idname,
                link.to_socket.name,
            )
            for link in material.node_tree.links
        )
    return hashlib.sha256(
        json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _configure_glass_shader(shader: bpy.types.Node, *, opacity: float = 1.0) -> None:
    _set_node_input(shader, "Base Color", (0.08, 0.16, 0.2, 1.0))
    _set_node_input(shader, "Roughness", 0.07)
    _set_node_input(shader, "IOR", 1.45)
    _set_node_input(shader, "Transmission Weight", 0.0)
    _set_node_input(shader, "Thin Wall", True)
    _set_node_input(shader, "Coat Weight", 0.5)
    _set_node_input(shader, "Coat Roughness", 0.06)
    _set_node_input(shader, "Alpha", opacity)


def _configure_glass_material(material: bpy.types.Material) -> None:
    material.diffuse_color = (0.08, 0.16, 0.2, 1.0)
    if hasattr(material, "surface_render_method"):
        material.surface_render_method = "DITHERED"
    if not material.use_nodes or material.node_tree is None:
        return
    for node in material.node_tree.nodes:
        if node.bl_idname == "ShaderNodeBsdfPrincipled":
            _configure_glass_shader(node)


def _scene_counts(reuse: dict[str, int]) -> dict[str, int]:
    mesh_objects = [obj for obj in bpy.data.objects if obj.type == "MESH"]
    for mesh in {obj.data for obj in mesh_objects}:
        mesh.calc_loop_triangles()
    return {
        "objects": len(bpy.data.objects),
        "mesh_objects": len(mesh_objects),
        "triangles": sum(len(obj.data.loop_triangles) for obj in mesh_objects),
        "unique_meshes": int(reuse["unique_meshes"]),
        "reused_mesh_instances": int(reuse["reused_mesh_instances"]),
        "materials": len(bpy.data.materials),
        "images": len(bpy.data.images),
        "reused_materials": int(reuse["reused_materials"]),
        "reused_images": int(reuse["reused_images"]),
        "scene_imports": 1,
        "camera_objects": sum(obj.type == "CAMERA" for obj in bpy.data.objects),
    }


def _subtree(root: bpy.types.Object) -> tuple[bpy.types.Object, ...]:
    result = [root]
    pending = list(root.children)
    while pending:
        item = pending.pop()
        result.append(item)
        pending.extend(item.children)
    return tuple(result)


def _artifact(
    pass_id: str,
    path: Path,
    media_type: str,
    dtype: str,
    shape: tuple[int, ...],
    index: dict[int, str],
) -> dict[str, object]:
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"BLENDER_WORKER_OUTPUT_MISSING:{pass_id}")
    return {
        "pass_id": pass_id,
        "path": str(path.resolve()),
        "sha256": _digest_file(path),
        "media_type": media_type,
        "dtype": dtype,
        "shape": shape,
        "index": dict(sorted(index.items())),
    }


def _depth_landmarks(path: Path, far_plane_m: float) -> list[float | None]:
    image = oiio.ImageInput.open(str(path))
    if image is None:
        raise ValueError("BLENDER_WORKER_DEPTH_OUTPUT_OPEN_FAILED")
    try:
        specification = image.spec()
        pixels = image.read_image(0, 0, 0, 1, "float")
        result = []
        for x_fraction, y_fraction in (
            (0.25, 0.25),
            (0.5, 0.25),
            (0.75, 0.25),
            (0.25, 0.5),
            (0.5, 0.5),
            (0.75, 0.5),
            (0.25, 0.75),
            (0.5, 0.75),
            (0.75, 0.75),
        ):
            x = min(
                specification.width - 1,
                max(0, round((specification.width - 1) * x_fraction)),
            )
            y = min(
                specification.height - 1,
                max(0, round((specification.height - 1) * y_fraction)),
            )
            value = float(pixels[y, x, 0])
            result.append(
                value if math.isfinite(value) and 0.0 < value < far_plane_m else None
            )
        return result
    finally:
        image.close()


def _indexed_pixel_counts(
    artifacts: list[dict[str, object]],
    pass_id: str,
    index: dict[int, str],
) -> dict[str, int]:
    artifact = next((item for item in artifacts if item["pass_id"] == pass_id), None)
    if artifact is None:
        return {}
    path = Path(str(artifact["path"]))
    image = oiio.ImageInput.open(str(path))
    if image is None:
        raise ValueError(f"BLENDER_WORKER_INDEX_OUTPUT_OPEN_FAILED:{pass_id}")
    try:
        raw = image.read_image(0, 0, 0, 1, "float")[..., 0]
        # Semantic/material IDs are integer labels carried by an Eevee VALUE AOV.
        # Antialiasing filters boundary pixels to fractional averages of the two
        # neighbouring indices; rounding those onto the nearest integer would
        # mislabel every object edge. Keep only pixels within a tight epsilon of
        # an integer and drop the ambiguous blended ones rather than misassign.
        rounded = np.rint(raw)
        crisp = np.isfinite(raw) & (np.abs(raw - rounded) <= _INDEX_LABEL_EPSILON)
        values, counts = np.unique(rounded[crisp].astype(np.int32), return_counts=True)
        visible = {
            index[int(value)]: int(count)
            for value, count in zip(values, counts, strict=True)
            if int(value) in index and int(count) > 0
        }
    finally:
        image.close()
    if not visible:
        raise ValueError(f"BLENDER_WORKER_INDEX_PASS_BLANK:{pass_id}")
    return dict(sorted(visible.items()))


def _matrix(values: list[float]) -> Matrix:
    return Matrix(
        tuple(
            tuple(float(values[row * 4 + column]) for column in range(4))
            for row in range(4)
        )
    )


def _flatten_matrix(matrix: Matrix) -> list[float]:
    return [float(matrix[row][column]) for row in range(4) for column in range(4)]


def _one_output(directory: Path, pattern: str) -> Path:
    paths = tuple(directory.glob(pattern))
    if len(paths) != 1:
        raise ValueError(
            f"BLENDER_WORKER_PASS_OUTPUT_COUNT_INVALID:{pattern}:{len(paths)}"
        )
    return paths[0]


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
