# Terrain todo

The owner actions owned here. Part of
[the todo index](../../../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The terrain authority | `O1_TERRAIN_BOUND_SURFACE_IDS`, `O5_...`, and `O6_...` are intersected with the sidecar, and `final_runtime` and the load path disagree about `garden.rear-ground`; `site.footpath`, `site.kerb`, and `site.verge` are in no set, so they stay slabs with a `0.05 m` void beneath and a `0.10` to `0.15 m` lip the robot jams on. Put terrain membership in the scene description and make every ground material either a terrain region or an explicit structure. (reviews `SIM-5`, `SC`) | One ground authority; free driving |
| Residential job site duplicate generation | Remove the second generation path in the MuJoCo terrain builder. The July 2026 attempt (`archive/2026-07/pr-225-single-terrain`) passed CI but rewrote the Genesis terrain builder the migration replaces. ([July 2026 triage](../../../../../plans/oct-29/abandoned-pr-triage-2026-07.md)) | Scene parity with the Genesis builder |
