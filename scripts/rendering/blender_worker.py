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
import OpenImageIO as oiio
from mathutils import Matrix

OFFLINE_RENDER_SCHEMA_REVISION = "offline-render-v1"
BACKEND_ID = "blender-eevee"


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
        {"mode", "package", "prepared", "result_path"}
        if config["mode"] == "prepare"
        else {"mode", "prepared", "request", "result_path"}
    )
    if set(config) != expected:
        raise ValueError("BLENDER_WORKER_CONFIG_SHAPE_INVALID")
    return config


def _prepare(config: dict[str, object]) -> dict[str, object]:
    package = config["package"]
    prepared = config["prepared"]
    stage_path = str(package["stage"]["path"])
    started = time.perf_counter()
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
    semantic_roots = _semantic_roots(package)
    _ensure_missing_uvs()
    _bind_package_materials(package, semantic_roots)
    image_reuse = _share_images()
    material_reuse = _share_materials()
    mesh_reuse = _share_mesh_datablocks()
    semantic_index = _assign_semantic_indices(semantic_roots)
    material_index = _assign_material_indices()
    _configure_scene(package["lighting"])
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
        "cache_hit": False,
        "timings_s": {
            "process_startup_s": 0.0,
            "cold_usd_import_s": import_s,
            "preparation_s": optimize_s,
            "cache_write_s": cache_write_s,
            "worker_total_s": time.perf_counter() - started,
        },
        "counts": counts,
    }


def _render(config: dict[str, object]) -> dict[str, object]:
    prepared = config["prepared"]
    request = config["request"]
    started = time.perf_counter()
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
    render_started = time.perf_counter()
    for sample in request["samples"]:
        try:
            _restore_frame_state(semantic_roots, baseline)
            success = _render_sample(
                sample,
                cameras[sample["camera_id"]],
                frames[sample["frame_id"]],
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
    _restore_frame_state(semantic_roots, baseline)
    timings = {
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
    result: dict[str, bpy.types.Object] = {}
    for semantic_id in package["semantic_ids"]:
        prim_name = package["semantic_prim_paths"][semantic_id].rsplit("/", 1)[-1]
        root = next(
            (
                obj
                for obj in bpy.data.objects
                if obj.get("renderer:semantic_id") == semantic_id
                or obj.get("renderer_semantic_id") == semantic_id
            ),
            by_name.get(prim_name),
        )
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
    _set_node_input(shader, "Alpha", float(record["opacity"]))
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
        if hasattr(material, "surface_render_method"):
            material.surface_render_method = "DITHERED"
    return material


def _set_node_input(
    node: bpy.types.Node, name: str, value: float | tuple[float, ...]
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
        digest = _mesh_digest(obj.data)
        existing = canonical.get(digest)
        if existing is None:
            canonical[digest] = obj.data
            continue
        obj.data = existing
        reused += 1
    return {"unique_meshes": len(canonical), "reused_mesh_instances": reused}


def _assign_semantic_indices(
    roots: dict[str, bpy.types.Object],
) -> dict[int, str]:
    result = {}
    for index, (semantic_id, root) in enumerate(sorted(roots.items()), start=1):
        result[index] = semantic_id
        root["offline_render_semantic_id"] = semantic_id
        for obj in _subtree(root):
            if obj.type == "MESH":
                obj.pass_index = index
                obj["offline_render_semantic_id"] = semantic_id
    return result


def _assign_material_indices() -> dict[int, str]:
    result = {}
    for index, material in enumerate(
        sorted(bpy.data.materials, key=lambda item: item.name), start=1
    ):
        material.pass_index = index
        result[index] = material.get("offline_render_material_id", material.name)
        if "glass" in material.name.lower():
            material.diffuse_color[3] = min(material.diffuse_color[3], 0.28)
            if hasattr(material, "surface_render_method"):
                material.surface_render_method = "DITHERED"
    return result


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
        if not material.use_nodes or material.node_tree is None:
            continue
        tree = material.node_tree
        object_info = tree.nodes.new("ShaderNodeObjectInfo")
        for name, output_name in (
            ("semantic_id", "Object Index"),
            ("material_id", "Material Index"),
        ):
            aov = tree.nodes.new("ShaderNodeOutputAOV")
            aov.name = name
            tree.links.new(object_info.outputs[output_name], aov.inputs["Value"])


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
    scene.frame_set(int(frame_record["frame_index"]) + 1)
    bpy.context.view_layer.update()
    _configure_pass_outputs(target, set(request["passes"]))

    stamps: dict[str, float] = {}

    def before(_scene: bpy.types.Scene) -> None:
        stamps["pre"] = time.perf_counter()

    def after(_scene: bpy.types.Scene) -> None:
        stamps["post"] = time.perf_counter()

    bpy.app.handlers.render_pre.append(before)
    bpy.app.handlers.render_post.append(after)
    render_call_started = time.perf_counter()
    try:
        bpy.ops.render.render(write_still=False)
    finally:
        bpy.app.handlers.render_pre.remove(before)
        bpy.app.handlers.render_post.remove(after)
    render_returned = time.perf_counter()
    artifacts: list[dict[str, object]] = []
    write_s = 0.0
    extraction_started = time.perf_counter()
    width = int(camera_record["resolution_px"][0])
    height = int(camera_record["resolution_px"][1])
    for pass_id in request["passes"]:
        if pass_id == "rgb":
            rgb_path = target / "rgb.png"
            write_started = time.perf_counter()
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGB"
            scene.render.image_settings.color_depth = "8"
            bpy.data.images["Render Result"].save_render(str(rgb_path), scene=scene)
            write_s += time.perf_counter() - write_started
            artifacts.append(
                _artifact(
                    pass_id,
                    rgb_path,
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
) -> None:
    for semantic_id, (matrix, hidden) in baseline.items():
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
    for material in mesh.materials:
        digest.update(_material_digest(material).encode())
    for layer in mesh.uv_layers:
        digest.update(layer.name.encode())
        for item in layer.data:
            digest.update(struct.pack("!ff", *item.uv))
    return digest.hexdigest()


def _image_digest(image: bpy.types.Image) -> str:
    path = Path(bpy.path.abspath(image.filepath)) if image.filepath else None
    if path is not None and path.is_file():
        return _digest_file(path)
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
