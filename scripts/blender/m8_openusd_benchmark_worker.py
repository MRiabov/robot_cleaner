#!/usr/bin/env python3
"""Blender-only worker for the M8 OpenUSD rendering proof of concept.

This file intentionally imports no project modules: Blender owns ``bpy`` and the
host process communicates through strict JSON files.
"""

from __future__ import annotations

import hashlib
import json
import math
import resource
import struct
import sys
import time
from pathlib import Path

import bpy
import OpenImageIO as oiio
from mathutils import Matrix, Vector

WORKER_REVISION = "m8-blender-worker-v1"


def main() -> int:
    config = _load_config()
    output_dir = Path(config["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    timings: dict[str, float] = {}
    if config["mode"] == "prepare":
        _clear_scene()
        import_started = time.perf_counter()
        bpy.ops.wm.usd_import(
            filepath=config["stage_path"],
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
            import_textures_mode="IMPORT_NONE",
            property_import_mode="ALL",
            merge_parent_xform=False,
            validate_meshes=False,
        )
        timings["cold_usd_import_s"] = time.perf_counter() - import_started
        prepare_started = time.perf_counter()
        semantic_roots = _semantic_roots(config["semantic_ids"])
        image_reuse = _share_images()
        material_reuse = _share_materials()
        reuse = _share_mesh_datablocks()
        reuse.update(image_reuse)
        reuse.update(material_reuse)
        _assign_semantic_indices(semantic_roots)
        _configure_scene(config)
        timings["preparation_s"] = time.perf_counter() - prepare_started
        cache_started = time.perf_counter()
        bpy.ops.wm.save_as_mainfile(filepath=config["cache_path"], compress=True)
        timings["cache_write_s"] = time.perf_counter() - cache_started
        # Saving a mainfile can invalidate existing RNA wrapper objects even
        # though the datablocks remain. Re-resolve stable semantic roots before
        # parity measurement and the cold reference render.
        semantic_roots = _semantic_roots(config["semantic_ids"])
        cache_hit = False
    else:
        cache_started = time.perf_counter()
        bpy.ops.wm.open_mainfile(filepath=config["cache_path"], load_ui=False)
        timings["cached_blend_load_s"] = time.perf_counter() - cache_started
        semantic_roots = _semantic_roots(config["semantic_ids"])
        reuse = {
            "unique_meshes": len(
                {obj.data for obj in bpy.data.objects if obj.type == "MESH"}
            ),
            "reused_mesh_instances": sum(obj.type == "MESH" for obj in bpy.data.objects)
            - len({obj.data for obj in bpy.data.objects if obj.type == "MESH"}),
            "reused_materials": 0,
            "reused_images": 0,
        }
        _configure_scene(config)
        cache_hit = True

    semantic_bounds = _semantic_bounds(semantic_roots)
    counts = _scene_counts(reuse)
    samples: list[dict[str, object]] = []
    camera_matrices: dict[str, list[float]] = {}
    output_files: list[str] = []
    if config["mode"] == "prepare":
        reference = _render_camera(config["cameras"][0], output_dir / "cold-reference")
        samples.append(reference)
        camera_matrices[reference["camera_key"]] = reference.pop("matrix_world")
        output_files.extend(reference["output_files"])
        timings["cold_first_render_s"] = float(reference["render_s"])
    else:
        render_started = time.perf_counter()
        for camera in config["cameras"]:
            sample = _render_camera(camera, output_dir / "stills")
            camera_matrices[sample["camera_key"]] = sample.pop("matrix_world")
            output_files.extend(sample["output_files"])
            samples.append(sample)
        timings["static_workload_s"] = time.perf_counter() - render_started
        if config["video"]["enabled"]:
            video = _render_video(config, semantic_roots, output_dir / "video-frames")
            timings.update(video["timings_s"])
            output_files.extend(video["output_files"])
            counts.update(video["counts"])
            counts["video_frames"] = int(config["video"]["frames"])

    timings["worker_total_s"] = time.perf_counter() - started
    result = {
        "schema_revision": "m8-blender-worker-result-v1",
        "worker_revision": WORKER_REVISION,
        "mode": config["mode"],
        "status": "SUCCEEDED",
        "blender_version": bpy.app.version_string,
        "render_engine": bpy.context.scene.render.engine,
        "render_backend": "OPENGL",
        "package_digest": config["package_digest"],
        "cache_key": config["cache_key"],
        "cache_hit": cache_hit,
        "timings_s": timings,
        "counts": counts,
        "semantic_ids": sorted(semantic_roots),
        "semantic_bounds_m": semantic_bounds,
        "camera_matrices": camera_matrices,
        "render_samples": samples,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "output_files": sorted(set(output_files)),
    }
    result_path = Path(config["result_path"])
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"M8_BLENDER_WORKER_RESULT={result_path}")
    return 0


def _load_config() -> dict[str, object]:
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if len(arguments) != 2 or arguments[0] != "--config":
        raise ValueError("BLENDER_WORKER_CONFIG_ARGUMENT_REQUIRED")
    config = json.loads(Path(arguments[1]).read_text())
    required = {
        "mode",
        "stage_path",
        "package_digest",
        "cache_key",
        "cache_path",
        "result_path",
        "output_dir",
        "semantic_ids",
        "cameras",
        "resolution",
        "samples",
        "video",
    }
    if set(config) != required:
        raise ValueError("BLENDER_WORKER_CONFIG_SHAPE_INVALID")
    if config["mode"] not in {"prepare", "benchmark"}:
        raise ValueError("BLENDER_WORKER_MODE_INVALID")
    return config


def _clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for item in tuple(collection):
            if item.users == 0:
                collection.remove(item)


def _semantic_roots(semantic_ids: list[str]) -> dict[str, bpy.types.Object]:
    by_name = {obj.name: obj for obj in bpy.data.objects}
    result: dict[str, bpy.types.Object] = {}
    for semantic_id in semantic_ids:
        candidates = (
            "Terrain" if semantic_id == "terrain.site.heightfield" else "",
            "s_" + semantic_id.encode().hex(),
        )
        root = next(
            (by_name[name] for name in candidates if name and name in by_name), None
        )
        if root is None:
            raise ValueError(f"BLENDER_WORKER_SEMANTIC_ROOT_MISSING:{semantic_id}")
        result[semantic_id] = root
    return result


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
        old = obj.data
        obj.data = existing
        reused += 1
        # Blender 5.2 can invalidate reassigned USD objects when their former
        # datablock is removed during this iteration. The zero-user block is not
        # retained in the cached mainfile, so defer reclamation to process exit.
        del old
    return {"unique_meshes": len(canonical), "reused_mesh_instances": reused}


def _assign_semantic_indices(roots: dict[str, bpy.types.Object]) -> None:
    for index, (semantic_id, root) in enumerate(sorted(roots.items()), start=1):
        root["m8_semantic_id"] = semantic_id
        for component, obj in enumerate(
            (item for item in _subtree(root) if item.type == "MESH")
        ):
            if obj.type == "MESH":
                obj.pass_index = index
                obj["m8_semantic_id"] = semantic_id
                obj.name = f"sem-{index:04d}-{component:03d}"


def _configure_scene(config: dict[str, object]) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = int(config["resolution"][0])
    scene.render.resolution_y = int(config["resolution"][1])
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True
    scene.render.use_file_extension = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.exr_codec = "ZIP"
    scene.render.fps = 30
    scene.world.color = (0.055, 0.075, 0.11)
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.eevee.taa_render_samples = int(config["samples"])
    scene.eevee.use_raytracing = False
    scene.eevee.use_shadows = False
    view_layer = scene.view_layers[0]
    view_layer.use_pass_z = True
    view_layer.use_pass_normal = True
    view_layer.use_pass_cryptomatte_object = True
    view_layer.pass_cryptomatte_depth = 2
    scene.render.image_settings.color_mode = "RGBA"
    if "M8BenchmarkCamera" not in bpy.data.objects:
        camera_data = bpy.data.cameras.new("M8BenchmarkCamera")
        camera = bpy.data.objects.new("M8BenchmarkCamera", camera_data)
        scene.collection.objects.link(camera)
    scene.camera = bpy.data.objects["M8BenchmarkCamera"]
    scene.camera.data.clip_start = 0.05
    scene.camera.data.clip_end = 220.0
    _ensure_light("M8BenchmarkSun", "SUN", (0.0, 0.0, 40.0), 2.2)
    area = _ensure_light("M8BenchmarkArea", "AREA", (0.0, -8.0, 18.0), 1250.0)
    area.data.shape = "DISK"
    area.data.size = 12.0
    area.rotation_euler = (math.radians(18), 0.0, math.radians(24))


def _ensure_light(
    name: str, light_type: str, location: tuple[float, float, float], energy: float
) -> bpy.types.Object:
    existing = bpy.data.objects.get(name)
    if existing is not None:
        return existing
    data = bpy.data.lights.new(name, light_type)
    data.energy = energy
    light = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(light)
    light.location = location
    if light_type == "SUN":
        light.rotation_euler = (math.radians(28), math.radians(-20), math.radians(-35))
        data.angle = math.radians(8)
    return light


def _render_camera(
    camera_record: dict[str, object], output_root: Path
) -> dict[str, object]:
    key = f"{camera_record['view_id']}--{camera_record['variant_id']}"
    target = output_root / key
    target.mkdir(parents=True, exist_ok=True)
    camera = bpy.context.scene.camera
    camera.matrix_world = _matrix(camera_record["matrix_world"])
    camera.data.angle_y = math.radians(float(camera_record["vertical_fov_deg"]))
    bpy.context.view_layer.update()
    scene = bpy.context.scene
    scene.frame_set(1)
    _configure_pass_outputs(target)
    scene.render.image_settings.file_format = "PNG"
    stamps: dict[str, float] = {}

    def before(_scene: bpy.types.Scene) -> None:
        stamps["pre"] = time.perf_counter()

    def after(_scene: bpy.types.Scene) -> None:
        stamps["post"] = time.perf_counter()

    def written(_scene: bpy.types.Scene) -> None:
        stamps["write"] = time.perf_counter()

    bpy.app.handlers.render_pre.append(before)
    bpy.app.handlers.render_post.append(after)
    bpy.app.handlers.render_write.append(written)
    try:
        bpy.ops.render.render(write_still=False)
    finally:
        bpy.app.handlers.render_pre.remove(before)
        bpy.app.handlers.render_post.remove(after)
        bpy.app.handlers.render_write.remove(written)
    rgb_started = time.perf_counter()
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    rgb_path = target / "rgb.png"
    bpy.data.images["Render Result"].save_render(str(rgb_path), scene=scene)
    rgb_write_s = time.perf_counter() - rgb_started
    depth_path = _one_output(target, "depth*.exr")
    normal_path = _one_output(target, "normal*.exr")
    semantic_path = _one_output(target, "semantic*.exr")
    semantic_map_path = target / "semantic-map.json"
    semantic_map_path.write_text(
        json.dumps(
            {
                obj.name: obj["m8_semantic_id"]
                for obj in bpy.data.objects
                if obj.type == "MESH" and "m8_semantic_id" in obj
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    outputs = [
        str(rgb_path),
        str(depth_path),
        str(normal_path),
        str(semantic_path),
        str(semantic_map_path),
    ]
    return {
        "camera_key": key,
        "render_s": stamps.get("post", time.perf_counter()) - stamps["pre"],
        "pass_write_s": stamps.get("write", stamps.get("post", time.perf_counter()))
        - stamps.get("post", stamps["pre"]),
        "rgb_write_s": rgb_write_s,
        "rgb_sha256": _digest_file(rgb_path),
        "passes_sha256": _combined_digest((depth_path, normal_path, semantic_path)),
        "depth_landmarks_m": _depth_landmarks(depth_path),
        "matrix_world": _flatten_matrix(camera.matrix_world),
        "output_files": outputs,
    }


def _depth_landmarks(exr_path: Path) -> list[float | None]:
    image = oiio.ImageInput.open(str(exr_path))
    if image is None:
        raise ValueError("BLENDER_WORKER_DEPTH_OUTPUT_OPEN_FAILED")
    try:
        specification = image.spec()
        width, height = specification.width, specification.height
        pixels = image.read_image(0, 0, 0, 1, "float")
        result: list[float | None] = []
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
            x = min(width - 1, max(0, round((width - 1) * x_fraction)))
            y = min(height - 1, max(0, round((height - 1) * y_fraction)))
            value = float(pixels[y, x, 0])
            result.append(
                value if math.isfinite(value) and 0.0 < value < 220.0 else None
            )
        return result
    finally:
        image.close()


def _configure_pass_outputs(target: Path) -> None:
    scene = bpy.context.scene
    tree = scene.compositing_node_group
    if tree is None:
        tree = bpy.data.node_groups.new("M8BenchmarkCompositor", "CompositorNodeTree")
        scene.compositing_node_group = tree
    scene.use_nodes = True
    tree.nodes.clear()
    render_layers = tree.nodes.new("CompositorNodeRLayers")
    for socket_name, basename, socket_type in (
        ("Depth", "depth", "FLOAT"),
        ("Normal", "normal", "VECTOR"),
        ("CryptoObject00", "semantic", "RGBA"),
    ):
        output = tree.nodes.new("CompositorNodeOutputFile")
        output.directory = str(target)
        output.file_name = basename
        output.file_output_items.new(socket_type, basename)
        output.format.file_format = "OPEN_EXR_MULTILAYER"
        output.format.color_mode = "RGB"
        output.format.color_depth = "32" if socket_name != "Normal" else "16"
        output.format.exr_codec = "ZIP"
        tree.links.new(render_layers.outputs[socket_name], output.inputs[basename])


def _render_video(
    config: dict[str, object],
    semantic_roots: dict[str, bpy.types.Object],
    output_dir: Path,
) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    # Static views need an explicit compositor for auxiliary file outputs.
    # Detaching it restores Blender's direct render-to-file path for RGB video
    # frames; an empty compositor silently suppresses the main image write.
    scene.compositing_node_group = None
    frames = int(config["video"]["frames"])
    cameras = [item for item in config["cameras"] if item["variant_id"] == "canonical"]
    if len(cameras) < 2:
        cameras = config["cameras"]
    originals = {
        semantic_id: (
            root.matrix_world.copy(),
            root.location.copy(),
            root.rotation_euler.copy(),
        )
        for semantic_id, root in semantic_roots.items()
        if _animation_kind(semantic_id) is not None
    }
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    render_s = 0.0
    write_s = 0.0
    frame_zero_transform_mismatches = 0
    files: list[str] = []
    for frame in range(frames):
        phase = 0.0 if frames == 1 else frame / (frames - 1)
        _set_video_camera(scene.camera, cameras, phase)
        _apply_object_motion(semantic_roots, originals, phase)
        scene.frame_set(frame + 1)
        if frame == 0:
            frame_zero_transform_mismatches = _frame_zero_transform_mismatches(
                scene.camera, cameras[0], semantic_roots, originals
            )
        path = output_dir / f"frame-{frame:04d}.png"
        scene.render.filepath = str(path)
        started = time.perf_counter()
        bpy.ops.render.render(write_still=False)
        rendered = time.perf_counter()
        bpy.data.images["Render Result"].save_render(str(path), scene=scene)
        completed = time.perf_counter()
        render_s += rendered - started
        write_s += completed - rendered
        files.append(str(path))
    for semantic_id, (matrix, location, rotation) in originals.items():
        root = semantic_roots[semantic_id]
        root.matrix_world = matrix
        root.location = location
        root.rotation_euler = rotation
    return {
        "timings_s": {
            "video_render_s": render_s,
            "video_image_write_s": write_s,
        },
        "counts": {
            "video_frame_zero_transform_mismatches": frame_zero_transform_mismatches,
            **{
                f"animated_{kind}_objects": sum(
                    _animation_kind(semantic_id) == kind for semantic_id in originals
                )
                for kind in ("gate", "window", "clutter", "foliage")
            },
        },
        "output_files": files,
    }


def _frame_zero_transform_mismatches(
    camera: bpy.types.Object,
    camera_record: dict[str, object],
    roots: dict[str, bpy.types.Object],
    originals: dict[str, tuple[Matrix, Vector, object]],
) -> int:
    expected_camera = _matrix(camera_record["matrix_world"])
    mismatches = int(_matrix_max_error(camera.matrix_world, expected_camera) > 1e-6)
    return mismatches + sum(
        _matrix_max_error(roots[semantic_id].matrix_world, matrix) > 1e-6
        for semantic_id, (matrix, _, _) in originals.items()
    )


def _matrix_max_error(first: Matrix, second: Matrix) -> float:
    return max(
        abs(first[row][column] - second[row][column])
        for row in range(4)
        for column in range(4)
    )


def _set_video_camera(
    camera: bpy.types.Object, cameras: list[dict[str, object]], phase: float
) -> None:
    if phase == 0.0:
        camera.matrix_world = _matrix(cameras[0]["matrix_world"])
        camera.data.angle_y = math.radians(float(cameras[0]["vertical_fov_deg"]))
        return
    scaled = phase * (len(cameras) - 1)
    left = min(len(cameras) - 1, int(scaled))
    right = min(len(cameras) - 1, left + 1)
    local = scaled - left
    left_matrix = _matrix(cameras[left]["matrix_world"])
    right_matrix = _matrix(cameras[right]["matrix_world"])
    left_location, left_rotation, _ = left_matrix.decompose()
    right_location, right_rotation, _ = right_matrix.decompose()
    camera.location = left_location.lerp(right_location, local)
    camera.rotation_mode = "QUATERNION"
    camera.rotation_quaternion = left_rotation.slerp(right_rotation, local)
    camera.data.angle_y = math.radians(
        float(cameras[left]["vertical_fov_deg"]) * (1.0 - local)
        + float(cameras[right]["vertical_fov_deg"]) * local
    )


def _apply_object_motion(
    roots: dict[str, bpy.types.Object],
    originals: dict[str, tuple[Matrix, Vector, object]],
    phase: float,
) -> None:
    if phase == 0.0:
        return
    amplitude = math.sin(math.pi * phase)
    for semantic_id, (_, location, rotation) in originals.items():
        root = roots[semantic_id]
        root.location = location.copy()
        root.rotation_mode = "XYZ"
        root.rotation_euler = rotation.copy()
        kind = _animation_kind(semantic_id)
        if kind == "gate":
            root.rotation_euler.z += math.radians(22.0) * amplitude
        elif kind == "window":
            root.rotation_euler.x += math.radians(12.0) * amplitude
        elif kind == "clutter":
            root.location.x += 0.18 * amplitude
        elif kind == "foliage":
            root.rotation_euler.y += math.radians(2.5) * math.sin(phase * math.tau)


def _animation_kind(semantic_id: str) -> str | None:
    lowered = semantic_id.lower()
    if lowered == "access.front-gate":
        return "gate"
    if lowered == "house.window.front.left.pane":
        return "window"
    if lowered == "asset.front.clutter.patio-chair":
        return "clutter"
    if lowered == "boundary.front-wall.hedge-cap":
        return "foliage"
    return None


def _semantic_bounds(
    roots: dict[str, bpy.types.Object],
) -> dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]]:
    result = {}
    for semantic_id, root in roots.items():
        points = [
            obj.matrix_world @ Vector(corner)
            for obj in _subtree(root)
            if obj.type == "MESH"
            for corner in obj.bound_box
        ]
        if not points:
            raise ValueError(f"BLENDER_WORKER_SEMANTIC_MESH_MISSING:{semantic_id}")
        result[semantic_id] = (
            tuple(min(point[index] for point in points) for index in range(3)),
            tuple(max(point[index] for point in points) for index in range(3)),
        )
    return result


def _scene_counts(reuse: dict[str, int]) -> dict[str, int]:
    mesh_objects = [obj for obj in bpy.data.objects if obj.type == "MESH"]
    for mesh in {obj.data for obj in mesh_objects}:
        mesh.calc_loop_triangles()
    return {
        "objects": len(bpy.data.objects),
        "mesh_objects": len(mesh_objects),
        "triangles": sum(len(obj.data.loop_triangles) for obj in mesh_objects),
        "unique_meshes": reuse["unique_meshes"],
        "reused_mesh_instances": reuse["reused_mesh_instances"],
        "materials": len(bpy.data.materials),
        "images": len(bpy.data.images),
        "reused_materials": reuse["reused_materials"],
        "reused_images": reuse["reused_images"],
    }


def _subtree(root: bpy.types.Object) -> tuple[bpy.types.Object, ...]:
    result = [root]
    pending = list(root.children)
    while pending:
        item = pending.pop()
        result.append(item)
        pending.extend(item.children)
    return tuple(result)


def _matrix(values: list[float]) -> Matrix:
    return Matrix(
        tuple(
            tuple(float(values[row * 4 + column]) for column in range(4))
            for row in range(4)
        )
    )


def _flatten_matrix(matrix: Matrix) -> list[float]:
    return [float(matrix[row][column]) for row in range(4) for column in range(4)]


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _one_output(directory: Path, pattern: str) -> Path:
    paths = tuple(directory.glob(pattern))
    if len(paths) != 1:
        raise ValueError(
            f"BLENDER_WORKER_PASS_OUTPUT_COUNT_INVALID:{pattern}:{len(paths)}"
        )
    return paths[0]


def _combined_digest(paths: tuple[Path, ...]) -> str:
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode())
        digest.update(bytes.fromhex(_digest_file(path)))
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
