"""Blender-hosted helper that exports visible mesh objects from `.blend` to GLB."""
# pyright: reportMissingImports=false, reportUnknownMemberType=false

from __future__ import annotations

import sys
from pathlib import Path

import bpy  # type: ignore[import-not-found]


def main() -> None:
    try:
        separator = sys.argv.index("--")
        (
            source_text,
            target_text,
            triangle_ceiling_text,
            *target_size_text,
        ) = sys.argv[separator + 1 :]
        source, target = Path(source_text), Path(target_text)
        triangle_ceiling = int(triangle_ceiling_text)
        target_size = tuple(float(value) for value in target_size_text)
        if len(target_size) != 3:
            raise ValueError
    except (ValueError, TypeError) as error:
        raise RuntimeError("O8_BLENDER_EXPORT_ARGUMENTS_INVALID") from error
    bpy.ops.wm.open_mainfile(filepath=str(source))
    meshes = [item for item in bpy.context.scene.objects if item.type == "MESH"]
    if not meshes:
        raise RuntimeError("O8_BLENDERKIT_SOURCE_GEOMETRY_MISSING")
    bpy.ops.object.select_all(action="DESELECT")
    for item in meshes:
        item.hide_set(False)
        item.hide_render = False
        item.select_set(True)
        _materialize_flat_colours(item)
    joined = _join_and_decimate_material_regions(meshes, triangle_ceiling)
    _normalize_dimensions(joined, target_size)
    bpy.context.view_layer.objects.active = joined
    bpy.ops.export_scene.gltf(
        filepath=str(target),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
    )


def _materialize_flat_colours(item: object) -> None:
    mesh = item.data
    if not mesh.materials:
        mesh.materials.append(bpy.data.materials.new(name="o8.default-material"))
    for index, material in enumerate(mesh.materials):
        if material is None:
            material = bpy.data.materials.new(name=f"o8.material-{index}")
            mesh.materials[index] = material
        material.use_nodes = True
        nodes = material.node_tree.nodes
        links = material.node_tree.links
        principled = next(
            (node for node in nodes if node.type == "BSDF_PRINCIPLED"), None
        )
        if principled is None:
            continue
        base_colour = principled.inputs.get("Base Color")
        if base_colour is None or base_colour.is_linked:
            continue
        colour = tuple(base_colour.default_value)
        image = bpy.data.images.new(
            name=f"o8.flat-colour-{item.name}-{index}", width=4, height=4
        )
        image.generated_color = colour
        image.pack()
        texture = nodes.new("ShaderNodeTexImage")
        texture.image = image
        links.new(texture.outputs["Color"], base_colour)


def _join_and_decimate_material_regions(
    meshes: list[object], triangle_ceiling: int
) -> object:
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="MATERIAL")
    bpy.ops.object.mode_set(mode="OBJECT")
    parts = [item for item in bpy.context.selected_objects if item.type == "MESH"]
    budgets = _allocate_triangle_budgets(parts, triangle_ceiling)
    for part, budget in zip(parts, budgets, strict=True):
        _decimate_to_budget(part, budget)
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    joined = parts[0]
    joined.name = "o8.prepared-source"
    _consolidate_materials(joined)
    _decimate_to_budget(joined, triangle_ceiling)
    return joined


def _allocate_triangle_budgets(parts: list[object], triangle_ceiling: int) -> list[int]:
    counts = []
    for part in parts:
        part.data.calc_loop_triangles()
        counts.append(len(part.data.loop_triangles))
    minimums = [min(count, 64) for count in counts]
    remaining = triangle_ceiling - sum(minimums)
    if remaining < 0:
        raise RuntimeError("O8_BLENDERKIT_MATERIAL_BUDGET_INVALID")
    weighted = [count - minimum for count, minimum in zip(counts, minimums)]
    total_weight = sum(weighted)
    extras = [
        int(remaining * weight / total_weight) if total_weight else 0
        for weight in weighted
    ]
    for index in sorted(
        range(len(parts)), key=lambda item: weighted[item], reverse=True
    )[: remaining - sum(extras)]:
        extras[index] += 1
    return [minimum + extra for minimum, extra in zip(minimums, extras)]


def _decimate_to_budget(part: object, target: int) -> None:
    for attempt in range(8):
        part.data.calc_loop_triangles()
        triangle_count = len(part.data.loop_triangles)
        if triangle_count <= target:
            return
        modifier = part.modifiers.new(name=f"o8.decimate-{attempt}", type="DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = max(0.001, target / triangle_count * 0.85)
        modifier.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = part
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def _consolidate_materials(joined: object) -> None:
    mesh = joined.data
    source_materials = tuple(mesh.materials)
    if not source_materials:
        return
    colours = [_representative_colour(material) for material in source_materials]
    atlas = bpy.data.images.new(
        name="o8.material-colour-atlas", width=len(colours), height=1
    )
    atlas.pixels = [component for colour in colours for component in colour]
    atlas.pack()
    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="o8.material-atlas")
    for polygon in mesh.polygons:
        source_index = min(polygon.material_index, len(colours) - 1)
        coordinate = ((source_index + 0.5) / len(colours), 0.5)
        for loop_index in polygon.loop_indices:
            uv_layer.data[loop_index].uv = coordinate
        polygon.material_index = 0
    material = bpy.data.materials.new(name="o8.material-atlas")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    principled = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = atlas
    material.node_tree.links.new(
        texture.outputs["Color"], principled.inputs["Base Color"]
    )
    mesh.materials.clear()
    mesh.materials.append(material)


def _representative_colour(material: object) -> tuple[float, float, float, float]:
    nodes = material.node_tree.nodes if material and material.use_nodes else ()
    principled = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
    if principled is None:
        return (0.8, 0.8, 0.8, 1.0)
    base_colour = principled.inputs.get("Base Color")
    if base_colour is None:
        return (0.8, 0.8, 0.8, 1.0)
    return tuple(base_colour.default_value)


def _normalize_dimensions(
    joined: object, target_size: tuple[float, float, float]
) -> None:
    vertices = joined.data.vertices
    minimum = [min(vertex.co[axis] for vertex in vertices) for axis in range(3)]
    maximum = [max(vertex.co[axis] for vertex in vertices) for axis in range(3)]
    centre = [(lower + upper) / 2.0 for lower, upper in zip(minimum, maximum)]
    scale = [
        target / (upper - lower)
        for target, lower, upper in zip(target_size, minimum, maximum)
    ]
    for vertex in vertices:
        vertex.co.x = (vertex.co.x - centre[0]) * scale[0]
        vertex.co.y = (vertex.co.y - centre[1]) * scale[1]
        vertex.co.z = (vertex.co.z - minimum[2]) * scale[2]


if __name__ == "__main__":
    main()
