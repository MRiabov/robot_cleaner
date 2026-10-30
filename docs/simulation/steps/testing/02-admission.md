# Admission testing

What proves the scene admission stage: a mismatched scene file is refused before
a backend starts, an unqualified spawn is refused, and the residential source
admits only its own exact files. Unit tests live beside the code.

Entry point: `scripts/environment/prepare_residential_source.py` writes the
registration that these tests admit.

## Integration

### A changed file in the scene artifacts is refused before the backend starts

#### Setup

An admitted residential source, then one changed file per case: the OpenUSD
stage, the asset closure, one closure member, the sidecar's inventory claim, and
the declared loader revision. The adapter builder is a fake that fails if it is
called.

#### Exercise

Validate the request with each mutation in turn.

#### Verify

`tests/general/simulation/test_environment_factory.py` — each case returns the
matching reason, such as `STAGE_ARTIFACT_MISMATCH`,
`ASSET_CLOSURE_MISMATCH`, `STAGE_INVENTORY_MISMATCH`, or
`LOADER_REVISION_MISMATCH`, and the builder is never called.

#### Fail

A mutation that still produces an accepted validation fails, because the scene
would then run as something other than what was registered.

### An unqualified spawn or an unsupported revision is refused structurally

#### Setup

A valid registration, an unknown spawn candidate id, and a revision set the
factory does not support.

#### Exercise

Validate each request.

#### Verify

`tests/general/simulation/test_environment_factory.py::test_unknown_spawn_and_incompatible_revisions_fail_structurally`
— the result is refused, carries `UNKNOWN_OR_INCOMPATIBLE_SPAWN` and
`UNSUPPORTED_REVISIONS`, and carries no resolved spawn.

#### Fail

A refusal that still exposes a spawn candidate id fails, because a caller would
read a spawn from a decision that said no.

### The residential source admits only its own exact files

#### Setup

The O5/O6 development source written by the preparation recipe.

#### Exercise

Derive the spawn registration from the neutral manifest, admit the exact
artifacts, then add a spawn candidate to the serialized registration and change
the manifest's revision and bytes.

#### Verify

`tests/environment_generation/test_residential_environment_source.py` — the
exact artifacts are accepted, and the added spawn, the revision disagreement,
and the changed bytes each fail with `SPAWN_SOURCE_MISMATCH`,
`UNSUPPORTED_REVISIONS`, or `NEUTRAL_MANIFEST_MISMATCH` before any loader runs.

### Admission imports no simulator or OpenUSD API

#### Setup

The admission module and the registration reader.

#### Exercise

Import both in a process with no simulator or `pxr` installed.

#### Verify

`tests/general/simulation/test_environment_factory.py::test_factory_import_does_not_load_pxr_or_genesis`
and
`tests/environment_generation/test_residential_environment_source.py::test_registration_loader_imports_without_pxr_or_genesis`
— both import cleanly, so admission can run before a backend exists and on a
machine that will never build one.

#### Fail

An admission module that needs `pxr` or a simulator to decide whether a scene
may load fails, because the decision has to be possible without either.
