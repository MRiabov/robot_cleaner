# Scene build steps todo

The owner actions owned here. Part of [the todo index](../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| One entry point for scene loading | Make `RegisteredEnvironmentFactory.validate` and the loader one call, delete `EnvironmentAdapterBuilder`, remove the direct-load path, and keep `LOADER_REVISION_MISMATCH` and `UNSUPPORTED_REVISIONS` on that path. ([simulation ADR 08](../ADR.md#08-one-entry-point-validates-and-builds)) | The MuJoCo scene builder |
| The registration read path | `load_residential_registration_manifest` re-hashes four files and re-derives the spawn list on every read, then every consumer parses the scene and sidecar again. Pass the typed record to the loader, or delete the registration and read the manifest. (review `VER-1`) | The scene loading stage; the MuJoCo builder |
| The revision bundle | Only four of the eight revision strings are compared with the scene, and `USD_NATIVE_LOADER_REVISION` is compared only to another copy of itself. Decide which revisions are checks, bind each to the artifact it names, and mark the rest as provenance. (review `VER-2`) | The freeze and invalidation claims; the loader-revision check |
| The stage readback | `validate_fixture_stage` runs after every export and again at every build, where it traverses every prim; its entry checks repeat `UsdSidecarEntry`. Validate once at export, bind the bytes by digest, and delete the duplicate model checks. (review `VER-3`) | The scene loading stage; corpus build time |
