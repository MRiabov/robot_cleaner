"""The block a live review copies: the draw, the machine, and the camera.

A review window shows a scene and a machine, and whoever reads the result needs
what the window does not say out loud: which worktree the code came from, which
draw and spawn were on screen, where the machine stood, and where the camera
pointed. `C` puts that block on the clipboard and prints it to the terminal, so
a session with no clipboard tool still has it.

Nothing here opens a window: the models and their text are what a session builds
from a running machine, so the block is testable without a display.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.mujoco.models import MuJoCoCamera, MuJoCoSceneStats
from robot_cleaner.simulation.scene.infrastructure.review.review_report import (
    CompiledSceneCounts,
    WorktreeIdentity,
)


class RobotPose(BaseModel):
    """Where the machine stood, and which way it faced, when the block was made."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    position_m: Vec3
    yaw_deg: Annotated[float, Field(ge=-180.0, le=180.0)]


class SessionDiagnostics(BaseModel):
    """Everything one reader needs to reopen the review that was on screen."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: Annotated[int, Field(ge=0)]
    profile: Annotated[str, Field(min_length=1, max_length=128)]
    spawn_mode: Annotated[str, Field(min_length=1, max_length=32)]
    selected_window_id: Annotated[str, Field(min_length=1, max_length=128)]
    generator_revision: Annotated[str, Field(min_length=1, max_length=128)]
    asset_catalog_revision: Annotated[str, Field(min_length=1, max_length=128)]
    compiled: CompiledSceneCounts
    robot: RobotPose
    camera: MuJoCoCamera
    worktree: WorktreeIdentity
    reopen_invocation: Annotated[str, Field(min_length=1)]

    def as_text(self) -> str:
        """Return the block one key puts on the clipboard."""
        counts = self.compiled
        robot = self.robot
        camera = self.camera
        changes = " (uncommitted changes)" if self.worktree.dirty else ""
        return (
            "\n".join(
                (
                    f"review scene: seed {self.seed} profile {self.profile} "
                    f"({self.spawn_mode} spawn, window {self.selected_window_id})",
                    f"worktree: {self.worktree.path} "
                    f"[{self.worktree.branch} @ {self.worktree.commit}{changes}]",
                    "scene revisions: "
                    f"generator {self.generator_revision}, "
                    f"catalogue {self.asset_catalog_revision}",
                    f"compiled: {counts.body_count} bodies, "
                    f"{counts.geom_count} geoms, "
                    f"{counts.degree_of_freedom_count} dof in "
                    f"{counts.compile_seconds:.3f} s",
                    f"robot: x={robot.position_m.x_m:+.2f} "
                    f"y={robot.position_m.y_m:+.2f} "
                    f"z={robot.position_m.z_m:+.2f} m, "
                    f"yaw={robot.yaw_deg:+.1f} deg",
                    f"camera: lookat ({camera.lookat[0]:.2f}, "
                    f"{camera.lookat[1]:.2f}, {camera.lookat[2]:.2f}) m, "
                    f"distance {camera.distance_m:.1f} m, "
                    f"azimuth {camera.azimuth_deg:.1f} deg, "
                    f"elevation {camera.elevation_deg:.1f} deg",
                    f"reopen: {self.reopen_invocation}",
                )
            )
            + "\n"
        )


def compiled_counts(stats: MuJoCoSceneStats) -> CompiledSceneCounts:
    """Return the compiled shape the copied block names."""
    return CompiledSceneCounts(
        semantic_id=stats.scene_id,
        static_geom_count=stats.static_geom_count,
        dynamic_body_count=stats.dynamic_body_count,
        visual_geom_count=stats.visual_geom_count,
        terrain_region_count=stats.terrain_region_count,
        mesh_count=stats.mesh_count,
        body_count=stats.body_count,
        geom_count=stats.geom_count,
        degree_of_freedom_count=stats.degree_of_freedom_count,
        compile_seconds=stats.compile_seconds,
    )
