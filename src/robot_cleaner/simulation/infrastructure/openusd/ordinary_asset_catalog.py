"""O8 catalog contracts plus compact project-owned non-acceptance fixtures."""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownVariableType=false

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from hashlib import sha256
from pathlib import Path
from typing import Literal

import numpy as np
import trimesh
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.infrastructure.openusd.assets import (
    PreparedRuntimeAsset,
    PreparedRuntimeComponent,
    PreparedTexture,
    RuntimeAssetRequest,
    prepare_runtime_asset,
)

O8_PROJECT_ASSET_REVISION = "m8-o8-project-owned-assets-v1"


class O8AssetOrigin(StrEnum):
    """Provenance class used to keep test fixtures out of accepted M8 scenes."""

    IMPORTED_CC0 = "IMPORTED_CC0"
    PROJECT_AUTHORED_FIXTURE = "PROJECT_AUTHORED_FIXTURE"


class O8AssetPathBase(StrEnum):
    """Path interpretation declared by persisted catalog manifests."""

    WORKING_DIRECTORY = "WORKING_DIRECTORY"
    CATALOG_ROOT = "CATALOG_ROOT"


class O8CatalogProfile(StrEnum):
    """Explicit consumers; accepted selectors never fall back to local fixtures."""

    CI_FIXTURE = "CI_FIXTURE"
    QUICK_PIPELINE_REVIEW = "QUICK_PIPELINE_REVIEW"
    SYNTHETIC_TRAINING = "SYNTHETIC_TRAINING"
    M8_RUNTIME = "M8_RUNTIME"
    M8_REVIEW = "M8_REVIEW"
    PERCEPTION_EVAL = "PERCEPTION_EVAL"
    ENV_012 = "ENV_012"


LOCAL_FIXTURE_PROFILES = frozenset(
    {
        O8CatalogProfile.CI_FIXTURE,
        O8CatalogProfile.QUICK_PIPELINE_REVIEW,
        O8CatalogProfile.SYNTHETIC_TRAINING,
    }
)


def o8_acceptance_status(profile: O8CatalogProfile) -> str:
    """Return acceptance eligibility without conflating development consumers."""
    return (
        "M8_ACCEPTANCE_ELIGIBLE"
        if profile is O8CatalogProfile.M8_REVIEW
        else f"BLOCKED_BY_O8_{profile.value}_ASSET_CATALOG"
    )


class O8AssetFamily(StrEnum):
    """Ordinary-object families with stable catalog identifiers."""

    SEDAN = "sedan"
    VAN = "van"
    BICYCLE = "bicycle"
    WHEELIE_BIN = "wheelie-bin"
    SHOVEL = "shovel"
    TYRE = "tyre"
    BENCH = "bench"
    PATIO_TABLE = "patio-table"
    PATIO_CHAIR = "patio-chair"
    TOY_BALL = "toy-ball"
    HOSE_REEL = "hose-reel"
    STORAGE_CRATE = "storage-crate"
    WATERING_CAN = "watering-can"
    PLANTER_POT = "planter-pot"
    GARDEN_GLOVES = "garden-gloves"


O8_OPTIONAL_ASSET_FAMILIES = frozenset({O8AssetFamily.VAN, O8AssetFamily.WHEELIE_BIN})
O8_ACCEPTANCE_ASSET_FAMILIES = tuple(
    family for family in O8AssetFamily if family not in O8_OPTIONAL_ASSET_FAMILIES
)


def o8_catalog_families(profile: O8CatalogProfile) -> tuple[O8AssetFamily, ...]:
    """Return the families selected by one explicit catalog consumer."""
    return (
        tuple(O8AssetFamily)
        if profile in LOCAL_FIXTURE_PROFILES
        else O8_ACCEPTANCE_ASSET_FAMILIES
    )


class O8AssetSpec(BaseModel):
    """Immutable family dimensions and preparation budget, independent of source."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    family: O8AssetFamily
    size_m: tuple[float, float, float]
    triangle_ceiling: int = Field(ge=1)
    texture_max_px: int = Field(default=256, ge=1, le=512)


class O8CatalogAsset(BaseModel):
    """Prepared runtime artifact plus the facts used for generic placement."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    origin: O8AssetOrigin
    specification: O8AssetSpec
    prepared: PreparedRuntimeAsset
    path_base: O8AssetPathBase = O8AssetPathBase.WORKING_DIRECTORY


class O8ImportedAssetSource(BaseModel):
    """Pinned local input for a selectively acquired external CC0 source GLB."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    family: O8AssetFamily
    source_glb: Path
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_uri: str = Field(pattern=r"^https://")
    source_revision: str = Field(min_length=1)
    license_id: Literal["CC0-1.0"] = "CC0-1.0"
    units: Literal["m"] = "m"
    up_axis: Literal["Y", "Z"]


O8_ASSET_SPECS = {
    spec.family: spec
    for spec in (
        O8AssetSpec(
            family=O8AssetFamily.SEDAN,
            size_m=(1.79, 4.38, 1.41),
            triangle_ceiling=1_500,
        ),
        O8AssetSpec(
            family=O8AssetFamily.VAN,
            size_m=(1.98, 4.80, 2.18),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.BICYCLE,
            size_m=(0.64, 1.82, 1.18),
            triangle_ceiling=1_500,
        ),
        O8AssetSpec(
            family=O8AssetFamily.WHEELIE_BIN,
            size_m=(0.70, 0.76, 1.10),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.SHOVEL,
            size_m=(0.17, 0.05, 1.10),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.TYRE,
            size_m=(0.60, 0.17, 0.59),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.BENCH,
            size_m=(1.16, 0.50, 0.89),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.PATIO_TABLE,
            size_m=(0.69, 0.69, 0.73),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.PATIO_CHAIR,
            size_m=(0.64, 0.63, 0.88),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.TOY_BALL,
            size_m=(0.22, 0.22, 0.22),
            triangle_ceiling=300,
            texture_max_px=128,
        ),
        O8AssetSpec(
            family=O8AssetFamily.HOSE_REEL,
            size_m=(0.47, 0.25, 0.56),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.STORAGE_CRATE,
            size_m=(0.30, 0.41, 0.27),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.WATERING_CAN,
            size_m=(0.19, 0.45, 0.20),
            triangle_ceiling=900,
        ),
        O8AssetSpec(
            family=O8AssetFamily.PLANTER_POT,
            size_m=(0.27, 0.27, 0.22),
            triangle_ceiling=300,
            texture_max_px=128,
        ),
        O8AssetSpec(
            family=O8AssetFamily.GARDEN_GLOVES,
            size_m=(0.23, 0.30, 0.08),
            triangle_ceiling=300,
            texture_max_px=128,
        ),
    )
}

Colour = tuple[int, int, int]
MeshParts = dict[Colour, list[trimesh.Trimesh]]
ModelBuilder = Callable[[], MeshParts]


def prepare_o8_local_fixture_catalog(
    output_dir: Path,
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Prepare lightweight project-owned fixtures for CI and pipeline diagnostics."""
    source_dir = output_dir / "source"
    prepared_dir = output_dir / "prepared"
    catalog: dict[O8AssetFamily, O8CatalogAsset] = {}
    for family, specification in O8_ASSET_SPECS.items():
        source_path = source_dir / f"{family.value}.source.glb"
        _write_source_glb(source_path, _BUILDERS[family]())
        prepared = prepare_runtime_asset(
            RuntimeAssetRequest(
                asset_id=f"o8.{family.value}",
                source_glb=source_path,
                source_sha256=_digest(source_path),
                license_id="PROJECT-OWNED",
                source_uri=f"project://m8/o8/{family.value}",
                source_revision=O8_PROJECT_ASSET_REVISION,
                target_triangles=specification.triangle_ceiling,
                texture_max_px=specification.texture_max_px,
                units="m",
                up_axis="Y",
            ),
            prepared_dir / family.value,
        )
        if prepared.triangle_count > specification.triangle_ceiling:
            raise ValueError(f"O8_ASSET_TRIANGLE_CEILING_EXCEEDED:{family.value}")
        source_path.unlink()
        asset = O8CatalogAsset(
            origin=O8AssetOrigin.PROJECT_AUTHORED_FIXTURE,
            specification=specification,
            prepared=prepared,
        )
        manifest = output_dir / f"{family.value}.catalog.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(asset.model_dump_json(indent=2) + "\n", encoding="utf-8")
        catalog[family] = asset
    source_dir.rmdir()
    return catalog


def prepare_o8_imported_asset_catalog(
    sources: tuple[O8ImportedAssetSource, ...], output_dir: Path
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Prepare one complete, explicitly pinned CC0 catalog through the P4 path.

    Acquisition is deliberately outside this function. Callers use the curated
    Poly Haven manifest/download step (or an individually verified CC0 gap
    source), then pass only local source files whose hashes are already pinned.
    """
    by_family = {source.family: source for source in sources}
    if len(by_family) != len(sources):
        raise ValueError("O8_IMPORTED_SOURCE_FAMILY_DUPLICATE")
    missing = set(O8_ACCEPTANCE_ASSET_FAMILIES) - set(by_family)
    if missing:
        family = min(missing, key=str)
        raise ValueError(f"O8_IMPORTED_SOURCE_FAMILY_MISSING:{family.value}")
    return _prepare_imported_sources(by_family, output_dir)


def prepare_o8_development_asset_catalog(
    sources: tuple[O8ImportedAssetSource, ...], output_dir: Path
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Overlay available imports on local fixtures for non-acceptance development."""
    prepare_o8_local_fixture_catalog(output_dir)
    by_family = {source.family: source for source in sources}
    if len(by_family) != len(sources):
        raise ValueError("O8_IMPORTED_SOURCE_FAMILY_DUPLICATE")
    if by_family:
        _prepare_imported_sources(by_family, output_dir)
    return load_o8_asset_catalog(
        output_dir, profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW
    )


def overlay_o8_development_imports(
    sources: tuple[O8ImportedAssetSource, ...], output_dir: Path
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Replace selected development fixtures with verified imported sources."""
    by_family = {source.family: source for source in sources}
    if len(by_family) != len(sources):
        raise ValueError("O8_IMPORTED_SOURCE_FAMILY_DUPLICATE")
    if by_family:
        _prepare_imported_sources(by_family, output_dir)
    return load_o8_asset_catalog(
        output_dir, profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW
    )


def _prepare_imported_sources(
    by_family: dict[O8AssetFamily, O8ImportedAssetSource], output_dir: Path
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Prepare pinned imported entries without synthesizing missing families."""
    catalog: dict[O8AssetFamily, O8CatalogAsset] = {}
    prepared_dir = output_dir / "prepared"
    for family, source in by_family.items():
        specification = O8_ASSET_SPECS[family]
        if (
            not source.source_glb.is_file()
            or _digest(source.source_glb) != source.source_sha256
        ):
            raise ValueError(f"O8_IMPORTED_SOURCE_CLOSURE_INVALID:{family.value}")
        prepared = prepare_runtime_asset(
            RuntimeAssetRequest(
                asset_id=f"o8.{family.value}",
                source_glb=source.source_glb,
                source_sha256=source.source_sha256,
                license_id=source.license_id,
                source_uri=source.source_uri,
                source_revision=source.source_revision,
                target_triangles=specification.triangle_ceiling,
                texture_max_px=specification.texture_max_px,
                units=source.units,
                up_axis=source.up_axis,
            ),
            prepared_dir / family.value,
        )
        prepared_size = tuple(
            maximum - minimum
            for minimum, maximum in zip(
                prepared.bounds_min_m, prepared.bounds_max_m, strict=True
            )
        )
        if any(
            abs(actual - expected) > 0.04
            for actual, expected in zip(
                prepared_size, specification.size_m, strict=True
            )
        ):
            raise ValueError(f"O8_IMPORTED_SOURCE_SCALE_INVALID:{family.value}")
        asset = O8CatalogAsset(
            origin=O8AssetOrigin.IMPORTED_CC0,
            specification=specification,
            prepared=prepared,
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / f"{family.value}.catalog.json").write_text(
            asset.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        catalog[family] = asset
    return catalog


def load_o8_asset_catalog(
    output_dir: Path, *, profile: O8CatalogProfile
) -> dict[O8AssetFamily, O8CatalogAsset]:
    """Load a complete prepared catalog and enforce its consumer boundary."""
    catalog: dict[O8AssetFamily, O8CatalogAsset] = {}
    for family in o8_catalog_families(profile):
        path = output_dir / f"{family.value}.catalog.json"
        if not path.is_file():
            raise ValueError(f"O8_ASSET_CATALOG_ENTRY_MISSING:{family.value}")
        asset = _resolve_catalog_asset_paths(
            O8CatalogAsset.model_validate_json(path.read_text(encoding="utf-8")),
            output_dir,
        )
        if asset.specification != O8_ASSET_SPECS[family]:
            raise ValueError(f"O8_ASSET_CATALOG_SPECIFICATION_MISMATCH:{family.value}")
        prepared = asset.prepared
        if (
            not prepared.runtime_glb.is_file()
            or _digest(prepared.runtime_glb) != prepared.runtime_glb_sha256
            or not prepared.usd_layer.is_file()
            or _digest(prepared.usd_layer) != prepared.usd_layer_sha256
        ):
            raise ValueError(f"O8_ASSET_CATALOG_CLOSURE_INVALID:{family.value}")
        if asset.origin is O8AssetOrigin.PROJECT_AUTHORED_FIXTURE:
            if (
                prepared.license_id != "PROJECT-OWNED"
                or prepared.source_revision != O8_PROJECT_ASSET_REVISION
            ):
                raise ValueError(f"O8_LOCAL_FIXTURE_PROVENANCE_INVALID:{family.value}")
            if profile not in LOCAL_FIXTURE_PROFILES:
                raise ValueError(
                    f"O8_IMPORTED_CATALOG_REQUIRED:{profile.value}:{family.value}"
                )
        elif prepared.license_id != "CC0-1.0" or not prepared.source_uri.startswith(
            "https://"
        ):
            raise ValueError(f"O8_IMPORTED_PROVENANCE_INVALID:{family.value}")
        catalog[family] = asset
    return catalog


def _resolve_catalog_asset_paths(
    asset: O8CatalogAsset, catalog_root: Path
) -> O8CatalogAsset:
    """Resolve portable catalog-relative closure paths at the consumer boundary."""
    if asset.path_base is O8AssetPathBase.WORKING_DIRECTORY:
        return asset
    root = catalog_root.resolve()
    prepared = asset.prepared
    base_texture = _resolve_texture_path(prepared.base_colour_texture, root)
    components = tuple(
        _resolve_component_paths(component, root) for component in prepared.components
    )
    return asset.model_copy(
        update={
            "prepared": prepared.model_copy(
                update={
                    "runtime_glb": _resolve_path(prepared.runtime_glb, root),
                    "usd_layer": _resolve_path(prepared.usd_layer, root),
                    "base_colour_texture": base_texture,
                    "components": components,
                }
            )
        }
    )


def _resolve_component_paths(
    component: PreparedRuntimeComponent, root: Path
) -> PreparedRuntimeComponent:
    return component.model_copy(
        update={
            "base_colour_texture": _resolve_texture_path(
                component.base_colour_texture, root
            )
        }
    )


def _resolve_texture_path(texture: PreparedTexture, root: Path) -> PreparedTexture:
    return texture.model_copy(
        update={"texture_path": _resolve_path(texture.texture_path, root)}
    )


def _resolve_path(path: Path, root: Path) -> Path:
    return path if path.is_absolute() else root / path


def _write_source_glb(path: Path, grouped_parts: MeshParts) -> None:
    scene = trimesh.Scene()
    for index, (colour, parts) in enumerate(grouped_parts.items()):
        mesh = trimesh.util.concatenate(parts)
        # The portable runtime GLB is authored in glTF's Y-up convention.
        # Preparation derives the separate Z-up USD copy; Genesis consumes this
        # exact unrotated runtime artifact per decision 02 in docs/simulation/scene/features/imported-assets/ADR.md.
        mesh.apply_transform(
            trimesh.transformations.rotation_matrix(-np.pi / 2.0, (1.0, 0.0, 0.0))
        )
        _apply_texture(mesh, colour)
        scene.add_geometry(mesh, geom_name=f"material-{index:02d}")
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.export(path, file_type="glb")


def _apply_texture(mesh: trimesh.Trimesh, colour: Colour) -> None:
    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    span = np.maximum(np.ptp(vertices[:, :2], axis=0), 1e-6)
    uv = (vertices[:, :2] - vertices[:, :2].min(axis=0)) / span
    highlight = tuple(min(255, channel + 14) for channel in colour)
    image = Image.new("RGB", (4, 4))
    image.putdata(
        tuple(
            highlight if (x + y) % 2 == 0 else colour
            for y in range(4)
            for x in range(4)
        )
    )
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, image=image)


def _box(
    size: tuple[float, float, float], centre: tuple[float, float, float]
) -> trimesh.Trimesh:
    return trimesh.creation.box(
        extents=size, transform=trimesh.transformations.translation_matrix(centre)
    )


def _tapered_box(
    bottom_size: tuple[float, float],
    top_size: tuple[float, float],
    z_range: tuple[float, float],
    *,
    centre_y_m: float = 0.0,
) -> trimesh.Trimesh:
    bottom_x, bottom_y = (value / 2.0 for value in bottom_size)
    top_x, top_y = (value / 2.0 for value in top_size)
    lower, upper = z_range
    vertices = np.asarray(
        (
            (-bottom_x, centre_y_m - bottom_y, lower),
            (bottom_x, centre_y_m - bottom_y, lower),
            (bottom_x, centre_y_m + bottom_y, lower),
            (-bottom_x, centre_y_m + bottom_y, lower),
            (-top_x, centre_y_m - top_y, upper),
            (top_x, centre_y_m - top_y, upper),
            (top_x, centre_y_m + top_y, upper),
            (-top_x, centre_y_m + top_y, upper),
        ),
        dtype=np.float64,
    )
    faces = np.asarray(
        (
            (0, 2, 1),
            (0, 3, 2),
            (4, 5, 6),
            (4, 6, 7),
            (0, 1, 5),
            (0, 5, 4),
            (1, 2, 6),
            (1, 6, 5),
            (2, 3, 7),
            (2, 7, 6),
            (3, 0, 4),
            (3, 4, 7),
        ),
        dtype=np.int64,
    )
    return trimesh.Trimesh(vertices=vertices, faces=faces, process=False)


def _cylinder(
    radius: float,
    start: tuple[float, float, float],
    end: tuple[float, float, float],
    *,
    sections: int = 12,
) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius, sections=sections, segment=(start, end))


def _torus(
    major_radius: float,
    minor_radius: float,
    centre: tuple[float, float, float],
    *,
    axis: str,
) -> trimesh.Trimesh:
    transform = trimesh.transformations.translation_matrix(centre)
    if axis == "x":
        transform = transform @ trimesh.transformations.rotation_matrix(
            np.pi / 2.0, (0.0, 1.0, 0.0)
        )
    elif axis == "y":
        transform = transform @ trimesh.transformations.rotation_matrix(
            np.pi / 2.0, (1.0, 0.0, 0.0)
        )
    return trimesh.creation.torus(
        major_radius,
        minor_radius,
        major_sections=20,
        minor_sections=8,
        transform=transform,
    )


def _vehicle(*, van: bool) -> MeshParts:
    width, length, height = (1.98, 4.80, 2.18) if van else (1.86, 4.20, 1.48)
    body_colour = (38, 88, 134) if van else (118, 32, 36)
    body = [
        _tapered_box((width, length), (width * 0.93, length * 0.94), (0.32, 0.92)),
        _tapered_box(
            (width * 0.88, length * (0.72 if van else 0.56)),
            (width * (0.82 if van else 0.72), length * (0.62 if van else 0.38)),
            (0.88, height),
            centre_y_m=0.20,
        ),
    ]
    tyres = [
        _cylinder(
            0.32,
            (x, y, 0.34),
            (x + (0.18 if x < 0 else -0.18), y, 0.34),
            sections=16,
        )
        for x in (-width / 2.0, width / 2.0)
        for y in (-length * 0.31, length * 0.31)
    ]
    glazing = [
        _box(
            (width * 0.76, 0.035, height * 0.34), (0.0, -length * 0.245, height * 0.73)
        ),
        _box(
            (width * 0.76, 0.035, height * 0.34), (0.0, length * 0.245, height * 0.73)
        ),
    ]
    lights = [
        _box((0.32, 0.035, 0.18), (x, -length / 2.0 - 0.01, 0.66))
        for x in (-width * 0.28, width * 0.28)
    ]
    return {
        body_colour: body,
        (26, 29, 32): tyres,
        (54, 96, 118): glazing,
        (226, 213, 154): lights,
    }


def _bicycle() -> MeshParts:
    wheel_y = 0.62
    wheels = [
        _torus(0.31, 0.025, (0.0, y, 0.34), axis="x") for y in (-wheel_y, wheel_y)
    ]
    frame_points = (
        ((0.0, -0.45, 0.36), (0.0, 0.08, 0.72)),
        ((0.0, 0.08, 0.72), (0.0, 0.48, 0.36)),
        ((0.0, 0.48, 0.36), (0.0, -0.45, 0.36)),
        ((0.0, -0.45, 0.36), (0.0, -0.24, 0.78)),
        ((0.0, -0.24, 0.78), (0.0, 0.08, 0.72)),
        ((0.0, 0.48, 0.36), (0.0, 0.55, 1.08)),
    )
    frame = [_cylinder(0.025, start, end, sections=8) for start, end in frame_points]
    fittings = [
        _box((0.58, 0.05, 0.04), (0.0, 0.54, 1.10)),
        _box((0.18, 0.24, 0.05), (0.0, -0.30, 0.82)),
    ]
    return {(24, 28, 30): wheels, (176, 55, 34): frame, (42, 36, 30): fittings}


def _wheelie_bin() -> MeshParts:
    return {
        (37, 91, 53): [
            _box((0.60, 0.64, 0.88), (0.0, 0.0, 0.51)),
            _box((0.68, 0.74, 0.10), (0.0, -0.01, 1.01)),
        ],
        (30, 34, 32): [
            _cylinder(0.11, (-0.31, 0.25, 0.13), (-0.39, 0.25, 0.13), sections=12),
            _cylinder(0.11, (0.31, 0.25, 0.13), (0.39, 0.25, 0.13), sections=12),
        ],
    }


def _shovel() -> MeshParts:
    return {
        (127, 77, 40): [
            _cylinder(0.025, (0.0, 0.0, 0.26), (0.0, 0.0, 1.42), sections=10)
        ],
        (92, 98, 101): [_box((0.28, 0.10, 0.34), (0.0, 0.0, 0.17))],
    }


def _tyre() -> MeshParts:
    return {(24, 26, 27): [_torus(0.25, 0.08, (0.0, 0.0, 0.33), axis="x")]}


def _bench() -> MeshParts:
    timber = [
        _box((1.16, 0.38, 0.10), (0.0, 0.0, 0.48)),
        _box((1.16, 0.10, 0.40), (0.0, 0.20, 0.69)),
    ]
    metal = [_box((0.08, 0.46, 0.46), (x, 0.0, 0.23)) for x in (-0.43, 0.43)]
    return {(132, 83, 43): timber, (45, 49, 51): metal}


def _patio_table() -> MeshParts:
    return {
        (116, 78, 45): [_box((1.30, 0.82, 0.08), (0.0, 0.0, 0.72))],
        (47, 50, 52): [
            _box((0.07, 0.07, 0.68), (x, y, 0.34))
            for x in (-0.52, 0.52)
            for y in (-0.28, 0.28)
        ],
    }


def _patio_chair() -> MeshParts:
    return {
        (119, 83, 48): [
            _box((0.52, 0.50, 0.07), (0.0, 0.0, 0.47)),
            _box((0.52, 0.07, 0.44), (0.0, 0.27, 0.72)),
        ],
        (49, 52, 54): [
            _box((0.05, 0.05, 0.45), (x, y, 0.225))
            for x in (-0.23, 0.23)
            for y in (-0.21, 0.21)
        ],
    }


def _toy_ball() -> MeshParts:
    ball = trimesh.creation.icosphere(subdivisions=2, radius=0.17)
    ball.apply_translation((0.0, 0.0, 0.17))
    return {(202, 73, 46): [ball]}


def _hose_reel() -> MeshParts:
    return {
        (38, 105, 62): [
            _torus(0.22, 0.035, (-0.15, 0.0, 0.38), axis="x"),
            _torus(0.22, 0.035, (0.15, 0.0, 0.38), axis="x"),
            _cylinder(0.12, (-0.16, 0.0, 0.38), (0.16, 0.0, 0.38), sections=12),
        ],
        (52, 55, 57): [
            _cylinder(0.025, (-0.24, 0.0, 0.12), (-0.24, 0.0, 0.62), sections=8),
            _cylinder(0.025, (0.24, 0.0, 0.12), (0.24, 0.0, 0.62), sections=8),
            _box((0.56, 0.06, 0.05), (0.0, 0.0, 0.10)),
        ],
    }


def _storage_crate() -> MeshParts:
    return {
        (106, 72, 43): [_box((0.74, 0.06, 0.46), (0.0, y, 0.23)) for y in (-0.23, 0.23)]
        + [_box((0.06, 0.40, 0.46), (x, 0.0, 0.23)) for x in (-0.34, 0.34)]
        + [_box((0.62, 0.40, 0.05), (0.0, 0.0, 0.025))]
    }


def _watering_can() -> MeshParts:
    return {
        (112, 120, 116): [
            _cylinder(0.095, (0.0, 0.0, 0.02), (0.0, 0.0, 0.18), sections=12),
            _cylinder(0.025, (0.0, 0.07, 0.12), (0.0, 0.34, 0.18), sections=8),
        ]
    }


def _planter_pot() -> MeshParts:
    return {
        (151, 88, 55): [_cylinder(0.13, (0.0, 0.0, 0.0), (0.0, 0.0, 0.22), sections=16)]
    }


def _garden_gloves() -> MeshParts:
    return {
        (112, 132, 60): [
            _box((0.10, 0.28, 0.05), (x, 0.0, 0.025)) for x in (-0.06, 0.06)
        ]
    }


_BUILDERS: dict[O8AssetFamily, ModelBuilder] = {
    O8AssetFamily.SEDAN: lambda: _vehicle(van=False),
    O8AssetFamily.VAN: lambda: _vehicle(van=True),
    O8AssetFamily.BICYCLE: _bicycle,
    O8AssetFamily.WHEELIE_BIN: _wheelie_bin,
    O8AssetFamily.SHOVEL: _shovel,
    O8AssetFamily.TYRE: _tyre,
    O8AssetFamily.BENCH: _bench,
    O8AssetFamily.PATIO_TABLE: _patio_table,
    O8AssetFamily.PATIO_CHAIR: _patio_chair,
    O8AssetFamily.TOY_BALL: _toy_ball,
    O8AssetFamily.HOSE_REEL: _hose_reel,
    O8AssetFamily.STORAGE_CRATE: _storage_crate,
    O8AssetFamily.WATERING_CAN: _watering_can,
    O8AssetFamily.PLANTER_POT: _planter_pot,
    O8AssetFamily.GARDEN_GLOVES: _garden_gloves,
}


def _digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
