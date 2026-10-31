"""Digest helpers for the isolated Blender worker."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import bpy

_IMAGE_DIGEST_CACHE: dict[tuple[str, int, int], str] = {}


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
    digest_input: dict[str, object] = {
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
                if isinstance(value, str) or value is None:
                    pass
                elif hasattr(value, "__iter__"):
                    value = tuple(float(component) for component in value)
                elif isinstance(value, int | float | bool):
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
        digest_input["nodes"] = sorted(nodes, key=repr)
        digest_input["links"] = sorted(
            (
                link.from_node.bl_idname,
                link.from_socket.name,
                link.to_node.bl_idname,
                link.to_socket.name,
            )
            for link in material.node_tree.links
        )
    return hashlib.sha256(
        json.dumps(digest_input, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
