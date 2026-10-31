# Scene build steps todo

The owner actions owned here. Part of [the todo index](../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| One entry point for scene loading | Make `RegisteredEnvironmentFactory.validate` and the loader one call, delete `EnvironmentAdapterBuilder`, remove the direct-load path, and keep `LOADER_REVISION_MISMATCH` and `UNSUPPORTED_REVISIONS` on that path. ([simulation ADR 08](../ADR.md#08-one-entry-point-validates-and-builds)) | The MuJoCo scene builder |
| The scene registration read path | `load_residential_registration_manifest` re-hashes four files and re-derives the spawn list on every read, then every consumer parses the scene and sidecar again. Delete the copied spawn list and its derivation, return the parsed manifest and sidecar from the reader, and delete `SPAWN_SOURCE_MISMATCH`. ([loading](02-loading.md), review `VER-1`) | The scene loading stage; the MuJoCo builder |
| The revision sources | Only four of the eight revision strings are compared with the scene, and `USD_NATIVE_LOADER_REVISION` is compared only to another copy of itself. Keep the scene checks and the loader-revision check, wire `LOADER_REVISION_MISMATCH` into the load path, add one digest over the backend, generator, assets, and job specification per attempt, and drop the claims that make the other strings gates. ([evaluation architecture](../../evaluation/architecture.md), review `VER-2`) | The freeze and invalidation claims; the loader-revision check |
| The OpenUSD stage readback | `validate_fixture_stage` runs after every export and again at every build, where it traverses every prim; its entry checks repeat `UsdSidecarEntry`. Validate once at export, verify the hash at load, delete the build-time traversal and the repeated entry checks, and compare built transforms, bounds, and roles in the binding check. ([loading](02-loading.md), review `VER-3`) | The scene loading stage; corpus build time |
