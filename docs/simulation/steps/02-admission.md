# Scene admission stage

Deciding whether the scene artifacts a caller holds are the scene it named, and
whether a backend may start on them.

## Purpose

Admission is the check between "these files exist" and "this scene may run". It
is read-only and it happens before any backend starts, because a scene that is
wrong at this point must cost nothing: no initialisation, no partial build, no
half-loaded scene to clean up.

It answers three questions. Are these the scene artifacts that were registered
for this manifest? Does every file still hash to what the registration says? Is
the requested spawn one that this scene qualified?

## Trigger

A caller asks for a run and supplies an `EnvironmentFactoryRequest`: the scene
manifest, the other scene artifacts, the revision set, a simulation seed, and
an optional requested spawn candidate id.

## Pre

- The scene artifacts exist at the locations the registration names.
- The factory holds at least one registration and the revision sets it supports.
- The caller has not started a backend, created a scene, or written into the
  scene artifacts directory.

## Reads

- `environment-registration.json`, written by the scene assembly stage.
- The neutral manifest, the OpenUSD stage, the OpenUSD stage sidecar, and the
  asset closure, each by location and exact content hash.
- The registered spawn candidate ids and the recorded default.

## Must not

- Start a backend, create a scene, or step simulation. Admission is a decision,
  not a build.
- Parse OpenUSD geometry to decide whether the scene is acceptable; the
  resolved-stage inventory and the sidecar carry what admission needs.
- Re-export, repair, relocate, or pad a missing file. A missing file is a
  refusal.
- Accept a spawn that the registration does not list, or fall back to the
  default when the requested id is wrong.
- Trust a path over a hash: a file that hashes differently is a different file,
  whatever its name.

## Do

`RegisteredEnvironmentFactory.validate` in
`src/robot_cleaner/simulation/environment/factory.py` takes the request and
returns one `EnvironmentFactoryValidation`. It finds the registration by the
neutral manifest's digest, compares each artifact reference in the request
against the registered one, and then calls `FilesystemArtifactVerifier.verify`,
which hashes each of the four files, checks the sidecar metadata and the asset
closure against the recorded inventory and resolver context, and returns a
`EnvironmentFactoryRejection` for every disagreement rather than stopping at the
first.

It then compares the request's `EnvironmentRevisionBundle` against the supported
set and resolves the requested spawn candidate id against the registration. The
default spawn is used only when the request asks for no candidate.

## Persist

Nothing. Admission writes no record and changes no file; the
`EnvironmentFactoryValidation` it returns is the record, and the caller keeps it
with the run it is about to start.

## Fail

The result carries one `EnvironmentFactoryRejection` per failure, each with a
code and a detail sentence:

| Code | Meaning |
| --- | --- |
| `NEUTRAL_MANIFEST_NOT_REGISTERED` | no registration matches this manifest digest |
| `NEUTRAL_MANIFEST_MISMATCH` | the manifest bytes are unavailable, invalid, or do not re-derive this registration |
| `STAGE_ARTIFACT_MISMATCH` | the OpenUSD stage file is missing or hashes differently |
| `STAGE_INVENTORY_MISMATCH` | the resolved-stage inventory digest or the exporter revision disagrees with the OpenUSD stage |
| `SIDECAR_MISMATCH` | the sidecar file is missing, or its metadata disagrees with the OpenUSD stage |
| `ASSET_CLOSURE_MISMATCH` | the closure is missing, or a closure member is missing or corrupt |
| `LOADER_REVISION_MISMATCH` | the request expects a loader revision this factory does not implement |
| `UNSUPPORTED_REVISIONS` | the revision set is not in the supported set |
| `UNKNOWN_OR_INCOMPATIBLE_SPAWN` | the spawn candidate is unknown, or is not qualified for this robot revision |
| `SPAWN_SOURCE_MISMATCH` | the registration's spawn choices do not re-derive from the neutral manifest |

An accepted validation always carries exactly one resolved spawn candidate id; a
refused one carries none. The two shapes are mutually exclusive, so a caller
cannot read a spawn from a refusal.

## Out

`EnvironmentFactoryValidation`: either `accepted` with one resolved spawn
candidate id, or refused with at least one rejection. The caller either stops,
or passes the request and the resolved spawn to the scene loading stage.

## Invariants

- No backend starts before an accepted validation, and no scene file is
  rewritten by admission.
- The accepted set of scene artifacts is exactly the registered one: no extra
  file, no missing file, no substituted file.
- The four files of the scene artifacts and the two schema revisions describe
  one scene; a manifest from one build and an OpenUSD stage from another are
  refused even when both are individually valid.
- The spawn is resolved from the manifest, never from a measurement of the built
  scene, because nothing has been built yet.
- Admission is repeatable: the same request against the same registration gives
  the same validation, and a stale registration keeps failing until it is
  rebuilt.
