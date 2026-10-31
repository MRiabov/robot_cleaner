"""P4 command-line preparation must emit the manifest consumed by its renderer."""

from json import loads
from pathlib import Path

from typer.testing import CliRunner

from robot_cleaner.orchestration.cli.main import app
from robot_cleaner.simulation.infrastructure.openusd.assets import (
    PreparedRuntimeAsset,
    write_tiny_project_owned_runtime_fixture,
)


def test_prepare_command_writes_renderable_prepared_asset_manifest(
    tmp_path: Path,
) -> None:
    source = tmp_path / "fixture-source.glb"
    write_tiny_project_owned_runtime_fixture(source)
    output_dir = tmp_path / "prepared"

    result = CliRunner().invoke(
        app,
        [
            "prepare-m8-runtime-asset",
            str(source),
            "--asset-id",
            "fixture.textured-lod",
            "--target-triangles",
            "12",
            "--source-uri",
            "project://m8/fixtures/textured-lod",
            "--source-revision",
            "fixture-v1",
            "--output-dir",
            str(output_dir),
        ],
    )

    assert result.exit_code == 0, result.output
    output = loads(result.output)
    manifest_path = Path(output["prepared_manifest"])
    assert manifest_path == output_dir / "fixture.textured-lod.prepared.json"
    prepared = PreparedRuntimeAsset.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    assert prepared.runtime_glb.is_file()
    assert prepared.usd_layer.is_file()
