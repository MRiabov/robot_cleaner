"""Pinned imported O7 bush/vine assets and deterministic foliage layouts."""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownVariableType=false

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps
from math import ceil, cos, radians, sin
from pathlib import Path
from shutil import move, which
from subprocess import CalledProcessError, run
from tempfile import mkdtemp
from typing import Any, Literal
from urllib.request import Request, urlopen

import trimesh
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.infrastructure.openusd.assets import (
    PreparedRuntimeAsset,
    RuntimeAssetRequest,
    prepare_runtime_asset,
)
from robot_cleaner.simulation.infrastructure.openusd.polyhaven_catalog import (
    _api_descriptor,
    _download_verified,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry

O7_VEGETATION_CATALOG_FILENAME = "o7-vegetation-catalog.json"


class O7VegetationAssetFamily(StrEnum):
    """Imported visual families used without changing collision authority."""

    BUSH = "BUSH"
    HEDGE = "HEDGE"
    VINE = "VINE"


class O7ArchiveMember(BaseModel):
    """One textured OBJ member selected from a pinned source archive."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    variant_name: str = Field(pattern=r"^[a-z0-9-]+$")
    obj_path: str
    diffuse_path: str

    @model_validator(mode="after")
    def validate_paths(self) -> "O7ArchiveMember":
        for value in (self.obj_path, self.diffuse_path):
            path = Path(value)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("O7_VEGETATION_ARCHIVE_PATH_UNSAFE")
        return self


class O7ImportedSourceSelection(BaseModel):
    """One pinned CC0 source with explicitly selected authored variants."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    upstream_source: Literal["POLYHAVEN", "OPENGAMEART"]
    family: O7VegetationAssetFamily
    source_id: str = Field(pattern=r"^[A-Za-z0-9_.-]+$")
    source_uri: str
    source_node_selectors: tuple[str, ...] = ()
    gltf_md5: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    include_md5: dict[str, str] = Field(default_factory=dict)
    archive_url: str | None = None
    archive_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    archive_members: tuple[O7ArchiveMember, ...] = ()
    target_triangles_per_variant: int = Field(ge=100, le=8000)
    texture_max_px: int = Field(ge=64, le=1024)

    @model_validator(mode="after")
    def validate_source_closure(self) -> "O7ImportedSourceSelection":
        if not self.source_uri.startswith("https://"):
            raise ValueError("O7_VEGETATION_SOURCE_URI_INVALID")
        if self.upstream_source == "POLYHAVEN":
            if (
                not self.source_node_selectors
                or len(self.source_node_selectors)
                != len(set(self.source_node_selectors))
                or self.gltf_md5 is None
                or not self.include_md5
                or self.archive_url is not None
                or self.archive_sha256 is not None
                or self.archive_members
            ):
                raise ValueError("O7_VEGETATION_POLYHAVEN_CLOSURE_INVALID")
        elif (
            not self.archive_url
            or not self.archive_url.startswith("https://opengameart.org/")
            or self.archive_sha256 is None
            or not self.archive_members
            or self.source_node_selectors
            or self.gltf_md5 is not None
            or self.include_md5
        ):
            raise ValueError("O7_VEGETATION_ARCHIVE_CLOSURE_INVALID")
        for relative_path, digest in self.include_md5.items():
            path = Path(relative_path)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("O7_VEGETATION_INCLUDE_PATH_UNSAFE")
            if len(digest) != 32 or any(
                character not in "0123456789abcdef" for character in digest
            ):
                raise ValueError("O7_VEGETATION_INCLUDE_MD5_INVALID")
        return self


class O7VegetationSourceManifest(BaseModel):
    """Curated source closure; this is not a provider metadata mirror."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1]
    catalog_revision: str = Field(min_length=1)
    source_resolution: Literal["1k"]
    assets: tuple[O7ImportedSourceSelection, ...]

    @model_validator(mode="after")
    def validate_unique_families(self) -> "O7VegetationSourceManifest":
        families = tuple(asset.family for asset in self.assets)
        if len(families) != len(set(families)):
            raise ValueError("O7_VEGETATION_FAMILY_DUPLICATE")
        return self


class O7VegetationCatalogAsset(BaseModel):
    """One prepared authored variant with complete source provenance."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    family: O7VegetationAssetFamily
    variant_id: str = Field(pattern=r"^[a-z0-9_.-]+$")
    upstream_source: Literal["POLYHAVEN", "OPENGAMEART"]
    source_id: str
    source_uri: str
    source_node_name: str
    prepared: PreparedRuntimeAsset


class O7VegetationCatalog(BaseModel):
    """Hash-bound imported catalog consumed by O7 stage composition."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1] = 1
    catalog_revision: str
    assets: tuple[O7VegetationCatalogAsset, ...]

    @model_validator(mode="after")
    def validate_assets(self) -> "O7VegetationCatalog":
        variants = tuple(asset.variant_id for asset in self.assets)
        if not variants or len(variants) != len(set(variants)):
            raise ValueError("O7_VEGETATION_VARIANT_IDS_INVALID")
        families = {asset.family for asset in self.assets}
        if families != set(O7VegetationAssetFamily):
            raise ValueError("O7_VEGETATION_FAMILY_COVERAGE_INVALID")
        return self

    def variants(
        self, family: O7VegetationAssetFamily
    ) -> tuple[O7VegetationCatalogAsset, ...]:
        return tuple(asset for asset in self.assets if asset.family is family)


class FoliagePlacement(BaseModel):
    """One deterministic runtime-mesh instance fitted inside a neutral box."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    variant_id: str
    center_m: tuple[float, float, float]
    scale: tuple[float, float, float]
    yaw_deg: float


def prepare_o7_vegetation_catalog(
    manifest_path: Path, output_dir: Path
) -> O7VegetationCatalog:
    """Selectively fetch, verify, prepare, and retain imported source bundles."""
    manifest = O7VegetationSourceManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    if output_dir.exists():
        raise ValueError(f"O7_VEGETATION_CATALOG_OUTPUT_EXISTS:{output_dir}")
    source_root = Path(mkdtemp(prefix="m8-o7-imported-vegetation-"))
    retained_source_root = source_root
    records: list[dict[str, object]] = []
    assets: list[O7VegetationCatalogAsset] = []
    try:
        for selection in manifest.assets:
            candidates: list[tuple[str, Path]] = []
            if selection.upstream_source == "POLYHAVEN":
                descriptor = _validated_descriptor(
                    selection, manifest.source_resolution
                )
                asset_root = source_root / selection.source_id
                gltf_path = asset_root / f"{selection.source_id}.gltf"
                assert selection.gltf_md5 is not None
                _download_verified(descriptor["url"], selection.gltf_md5, gltf_path)
                for relative_path, expected_md5 in sorted(
                    selection.include_md5.items()
                ):
                    include = descriptor["include"][relative_path]
                    _download_verified(
                        include["url"], expected_md5, asset_root / relative_path
                    )
                for index, source_node_selector in enumerate(
                    selection.source_node_selectors
                ):
                    assembled = (
                        source_root
                        / "assembled"
                        / (f"{selection.family.value.lower()}.{index + 1}.glb")
                    )
                    _assemble_selected_glb(gltf_path, assembled, source_node_selector)
                    candidates.append((source_node_selector, assembled))
                entry: dict[str, object] = {
                    "upstream_source": selection.upstream_source,
                    "family": selection.family.value,
                    "source_id": selection.source_id,
                    "source_page": selection.source_uri,
                    "gltf_md5": selection.gltf_md5,
                    "source_node_selectors": selection.source_node_selectors,
                    "include_md5": selection.include_md5,
                }
            else:
                assert selection.archive_url is not None
                assert selection.archive_sha256 is not None
                archive_path = source_root / selection.source_id / "source.7z"
                _download_verified_sha256(
                    selection.archive_url,
                    selection.archive_sha256,
                    archive_path,
                )
                extracted = source_root / selection.source_id / "extracted"
                _extract_7z(archive_path, extracted)
                for index, member in enumerate(selection.archive_members):
                    assembled = (
                        source_root
                        / "assembled"
                        / (f"{selection.family.value.lower()}.{index + 1}.glb")
                    )
                    _assemble_textured_obj(
                        extracted / member.obj_path,
                        extracted / member.diffuse_path,
                        assembled,
                    )
                    candidates.append((member.variant_name, assembled))
                entry = {
                    "upstream_source": selection.upstream_source,
                    "family": selection.family.value,
                    "source_id": selection.source_id,
                    "source_page": selection.source_uri,
                    "archive_url": selection.archive_url,
                    "archive_sha256": selection.archive_sha256,
                    "archive_members": [
                        member.model_dump(mode="json")
                        for member in selection.archive_members
                    ],
                }
            for index, (source_node_name, assembled) in enumerate(candidates):
                variant_id = f"{selection.family.value.lower()}.{index + 1}"
                prepared = prepare_runtime_asset(
                    RuntimeAssetRequest(
                        asset_id=f"o7.{variant_id}",
                        source_glb=assembled,
                        source_sha256=_sha256(assembled),
                        license_id="CC0-1.0",
                        source_uri=selection.source_uri,
                        source_revision=(
                            f"{manifest.catalog_revision}:{selection.upstream_source}:"
                            f"{selection.source_id}:{source_node_name}"
                        ),
                        target_triangles=selection.target_triangles_per_variant,
                        texture_max_px=selection.texture_max_px,
                        units="m",
                        up_axis="Y",
                    ),
                    output_dir / "prepared" / variant_id,
                )
                assets.append(
                    O7VegetationCatalogAsset(
                        family=selection.family,
                        variant_id=variant_id,
                        upstream_source=selection.upstream_source,
                        source_id=selection.source_id,
                        source_uri=selection.source_uri,
                        source_node_name=source_node_name,
                        prepared=prepared,
                    )
                )
            records.append(entry)
        retained_parent = output_dir / "review-sources"
        retained_parent.mkdir(parents=True, exist_ok=True)
        retained_source_root = Path(
            move(
                str(source_root),
                retained_parent / manifest.catalog_revision,
            )
        )
        catalog = O7VegetationCatalog(
            catalog_revision=manifest.catalog_revision, assets=tuple(assets)
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / O7_VEGETATION_CATALOG_FILENAME).write_text(
            catalog.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        _write_acquisition_lock(catalog, records, retained_source_root, output_dir)
        return catalog
    except BaseException as error:
        error.add_note(
            f"verified O7 imported source workspace retained at {retained_source_root}"
        )
        raise


def load_o7_vegetation_catalog(output_dir: Path) -> O7VegetationCatalog:
    """Load a complete CC0 catalog and reject missing or modified derivatives."""
    path = output_dir / O7_VEGETATION_CATALOG_FILENAME
    if not path.is_file():
        raise ValueError("O7_IMPORTED_VEGETATION_CATALOG_REQUIRED")
    catalog = O7VegetationCatalog.model_validate_json(path.read_text(encoding="utf-8"))
    catalog = catalog.model_copy(
        update={
            "assets": tuple(
                asset.model_copy(
                    update={
                        "prepared": asset.prepared.model_copy(
                            update={
                                "runtime_glb": _catalog_member_path(
                                    output_dir, asset.prepared.runtime_glb
                                ),
                                "usd_layer": _catalog_member_path(
                                    output_dir, asset.prepared.usd_layer
                                ),
                                "base_colour_texture": (
                                    asset.prepared.base_colour_texture.model_copy(
                                        update={
                                            "texture_path": _catalog_member_path(
                                                output_dir,
                                                asset.prepared.base_colour_texture.texture_path,
                                            )
                                        }
                                    )
                                ),
                                "components": tuple(
                                    component.model_copy(
                                        update={
                                            "base_colour_texture": (
                                                component.base_colour_texture.model_copy(
                                                    update={
                                                        "texture_path": _catalog_member_path(
                                                            output_dir,
                                                            component.base_colour_texture.texture_path,
                                                        )
                                                    }
                                                )
                                            )
                                        }
                                    )
                                    for component in asset.prepared.components
                                ),
                            }
                        )
                    }
                )
                for asset in catalog.assets
            )
        }
    )
    for asset in catalog.assets:
        prepared = asset.prepared
        if (
            prepared.license_id != "CC0-1.0"
            or prepared.source_uri != asset.source_uri
            or not prepared.source_uri.startswith("https://")
            or not prepared.runtime_glb.is_file()
            or _sha256(prepared.runtime_glb) != prepared.runtime_glb_sha256
            or not prepared.usd_layer.is_file()
            or _sha256(prepared.usd_layer) != prepared.usd_layer_sha256
        ):
            raise ValueError(
                f"O7_VEGETATION_CATALOG_CLOSURE_INVALID:{asset.variant_id}"
            )
    return catalog


def _catalog_member_path(output_dir: Path, authored_path: Path) -> Path:
    """Resolve a prepared member after its catalog moves to another worktree."""
    if authored_path.is_file():
        return authored_path
    try:
        prepared_index = authored_path.parts.index("prepared")
    except ValueError:
        return authored_path
    return output_dir.joinpath(*authored_path.parts[prepared_index:])


def foliage_placements(
    geometry: BoxGeometry,
    variants: tuple[O7VegetationCatalogAsset, ...],
    *,
    hedge: bool,
    variation_seed: int,
) -> tuple[FoliagePlacement, ...]:
    """Fit varied authored shrubs inside one shrub or hedge collision proxy."""
    if not variants:
        raise ValueError("O7_VEGETATION_PLACEMENT_VARIANTS_REQUIRED")
    along_x = geometry.size_x_m >= geometry.size_y_m
    length_m = geometry.size_x_m if along_x else geometry.size_y_m
    # A clipped garden hedge must read as one complete foliage volume from
    # either side, not as a sparse row of round shrubs.  Use two staggered,
    # strongly overlapping rows while retaining authored leaf silhouettes.
    # The six-module cap keeps the complete hedge below the 8,000-triangle
    # vegetation ceiling.
    module_budget = max(asset.prepared.triangle_count for asset in variants)
    max_modules = min(6, max(1, 8000 // module_budget))
    natural_module_length_m = max(0.6, geometry.size_z_m * 0.85)
    dense_bush = not hedge and variants[0].family is O7VegetationAssetFamily.BUSH
    row_count = 2 if hedge and max_modules >= 4 else (3 if dense_bush else 1)
    column_count = (
        min(
            max_modules // row_count,
            max(1, ceil(length_m / natural_module_length_m)),
        )
        if hedge
        else 1
    )
    cell_length_m = length_m / column_count
    length_overlap = 1.42 if hedge else 1.08
    placements: list[FoliagePlacement] = []
    for index in range(column_count * row_count):
        column = index % column_count
        row = index // column_count
        variant = variants[(variation_seed + index * 3) % len(variants)]
        prepared = variant.prepared
        source_size = tuple(
            maximum - minimum
            for minimum, maximum in zip(
                prepared.bounds_min_m, prepared.bounds_max_m, strict=True
            )
        )
        target_size = (
            (
                cell_length_m * length_overlap,
                geometry.size_y_m * (0.78 if row_count == 2 else 1.0),
                geometry.size_z_m * 1.08,
            )
            if along_x
            else (
                geometry.size_x_m * (0.78 if row_count == 2 else 1.0),
                cell_length_m * length_overlap,
                geometry.size_z_m * 1.08,
            )
        )
        scale = tuple(
            target / source
            for target, source in zip(target_size, source_size, strict=True)
        )
        length_offset = ((column + 0.5) / column_count - 0.5) * length_m
        depth_offset = (
            ((row + 0.5) / row_count - 0.5)
            * (geometry.size_y_m if along_x else geometry.size_x_m)
            * 0.42
        )
        center = (
            geometry.center_x_m + (length_offset if along_x else depth_offset),
            geometry.center_y_m + (depth_offset if along_x else length_offset),
            geometry.center_z_m,
        )
        if hedge:
            yaw_variation = (variation_seed + index * 47) % 3 - 1
        elif dense_bush:
            yaw_variation = variation_seed % 17 + index * 60
        else:
            yaw_variation = (variation_seed + index * 47) % 13 - 6
        yaw_deg = geometry.yaw_deg + yaw_variation
        placements.append(
            FoliagePlacement(
                variant_id=variant.variant_id,
                center_m=center,
                scale=scale,
                yaw_deg=yaw_deg,
            )
        )
    return tuple(placements)


def source_origin_position(
    placement: FoliagePlacement, prepared: PreparedRuntimeAsset
) -> tuple[float, float, float]:
    """Return Genesis/USD translation after scale and yaw about source origin."""
    source_center = tuple(
        (minimum + maximum) / 2.0
        for minimum, maximum in zip(
            prepared.bounds_min_m, prepared.bounds_max_m, strict=True
        )
    )
    scaled_x = source_center[0] * placement.scale[0]
    scaled_y = source_center[1] * placement.scale[1]
    angle = radians(placement.yaw_deg)
    rotated_x = scaled_x * cos(angle) - scaled_y * sin(angle)
    rotated_y = scaled_x * sin(angle) + scaled_y * cos(angle)
    rotated_z = source_center[2] * placement.scale[2]
    return (
        placement.center_m[0] - rotated_x,
        placement.center_m[1] - rotated_y,
        placement.center_m[2] - rotated_z,
    )


def _validated_descriptor(
    selection: O7ImportedSourceSelection, resolution: str
) -> dict[str, Any]:
    descriptor = _api_descriptor(selection.source_id)
    try:
        gltf = descriptor["gltf"][resolution]["gltf"]
        includes = gltf["include"]
    except (KeyError, TypeError) as error:
        raise ValueError(
            f"O7_POLYHAVEN_GLTF_DESCRIPTOR_MISSING:{selection.source_id}"
        ) from error
    if gltf.get("md5") != selection.gltf_md5:
        raise ValueError(f"O7_POLYHAVEN_GLTF_PIN_MISMATCH:{selection.source_id}")
    if set(includes) != set(selection.include_md5) or any(
        includes[path].get("md5") != digest
        for path, digest in selection.include_md5.items()
    ):
        raise ValueError(f"O7_POLYHAVEN_INCLUDE_PIN_MISMATCH:{selection.source_id}")
    if not isinstance(gltf.get("url"), str) or not gltf["url"].startswith(
        "https://dl.polyhaven.org/"
    ):
        raise ValueError(f"O7_POLYHAVEN_DOWNLOAD_HOST_INVALID:{selection.source_id}")
    return gltf


def _download_verified_sha256(url: str, expected: str, target: Path) -> None:
    """Fetch one pinned source archive from the allow-listed OGA host."""
    if not url.startswith("https://opengameart.org/"):
        raise ValueError("O7_VEGETATION_ARCHIVE_HOST_INVALID")
    request = Request(url, headers={"User-Agent": "robot-cleaner-m8/1.0"})
    with urlopen(request, timeout=120) as response:  # noqa: S310 - host validated
        content = response.read()
    if sha256(content).hexdigest() != expected:
        raise ValueError("O7_VEGETATION_ARCHIVE_HASH_MISMATCH")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def _extract_7z(archive: Path, output_dir: Path) -> None:
    """Extract the pinned OGA archive with the system 7-Zip executable."""
    executable = which("7z")
    if executable is None:
        raise RuntimeError("O7_VEGETATION_7Z_REQUIRED")
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        run(  # noqa: S603 - executable resolved from the fixed program name
            [executable, "x", "-y", str(archive), f"-o{output_dir}"],
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (CalledProcessError, OSError) as error:
        raise RuntimeError("O7_VEGETATION_ARCHIVE_EXTRACTION_FAILED") from error


def _assemble_textured_obj(
    obj_path: Path, diffuse_path: Path, output_path: Path
) -> None:
    """Convert one authored OBJ plus alpha foliage texture into a portable GLB."""
    if not obj_path.is_file() or not diffuse_path.is_file():
        raise ValueError("O7_VEGETATION_ARCHIVE_MEMBER_MISSING")
    loaded = trimesh.load_mesh(obj_path, process=False)
    if not isinstance(loaded, trimesh.Trimesh) or not len(loaded.faces):
        raise ValueError("O7_VEGETATION_ARCHIVE_GEOMETRY_MISSING")
    uv = getattr(loaded.visual, "uv", None)
    if uv is None or len(uv) != len(loaded.vertices):
        raise ValueError("O7_VEGETATION_ARCHIVE_UV_MISSING")
    texture = Image.open(diffuse_path).convert("RGBA")
    material = trimesh.visual.material.PBRMaterial(
        name="hedge_leaves",
        baseColorTexture=texture,
        metallicFactor=0.0,
        roughnessFactor=1.0,
        alphaMode="MASK",
        alphaCutoff=0.5,
        doubleSided=True,
    )
    loaded.visual = trimesh.visual.TextureVisuals(uv=uv, material=material)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    trimesh.Scene(loaded).export(output_path, file_type="glb")


def _assemble_selected_glb(
    gltf_path: Path, output_path: Path, source_node_selector: str
) -> None:
    """Assemble one stable named/prefixed variant, selecting its densest authored LOD."""
    loaded = trimesh.load(gltf_path, force="scene", process=False)
    if not isinstance(loaded, trimesh.Scene) or not loaded.geometry:
        raise ValueError(f"O7_VEGETATION_SOURCE_GEOMETRY_MISSING:{gltf_path.stem}")
    matches: list[tuple[int, str]] = []
    for node_name in loaded.graph.nodes_geometry:
        if node_name == source_node_selector or node_name.startswith(
            source_node_selector
        ):
            _, geometry_name = loaded.graph[node_name]
            matches.append((len(loaded.geometry[geometry_name].faces), node_name))
    if not matches:
        raise ValueError(
            f"O7_VEGETATION_SOURCE_NODE_MISSING:{gltf_path.stem}:{source_node_selector}"
        )
    _, selected_node = max(matches)
    transform, geometry_name = loaded.graph[selected_node]
    selected = loaded.geometry[geometry_name].copy()
    selected.apply_transform(transform)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    trimesh.Scene(selected).export(output_path, file_type="glb")


def _write_acquisition_lock(
    catalog: O7VegetationCatalog,
    records: list[dict[str, object]],
    review_source_root: Path,
    output_dir: Path,
) -> None:
    by_family: dict[O7VegetationAssetFamily, list[O7VegetationCatalogAsset]] = {
        family: [] for family in O7VegetationAssetFamily
    }
    for asset in catalog.assets:
        by_family[asset.family].append(asset)
    payload = {
        "schema_version": 1,
        "catalog_revision": catalog.catalog_revision,
        "source_bundles_retained": True,
        "review_source_root": str(review_source_root),
        "assets": [
            {
                **record,
                "prepared_variants": [
                    {
                        "variant_id": asset.variant_id,
                        "runtime_glb_sha256": asset.prepared.runtime_glb_sha256,
                        "runtime_triangles": asset.prepared.triangle_count,
                    }
                    for asset in by_family[O7VegetationAssetFamily(record["family"])]
                ],
            }
            for record in records
        ],
    }
    (output_dir / "o7-vegetation-acquisition-lock.json").write_text(
        dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
