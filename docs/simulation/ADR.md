# Simulation decisions

Numbered decisions owned by the simulation epic. The entry format is in [the
docs conventions](../docs-conventions.md#decisions).

### 01. Blender is not the authoritative static renderer

**Decided:** Blender is not the authority for static review or data-adequacy
images, and this entry is kept so it is not reopened.
[04](#04-openusd-stays-as-the-scene-interchange-format) keeps OpenUSD and the
renderer-neutral lifecycle, and
[05](#05-blender-is-one-optional-renderer-behind-the-render-contract) keeps
Blender optional behind it.

**Why:** authority would put a Blender-versus-simulator parity corpus and an
external executable on the acceptance path, and the acceptance path needs
neither. Draft PR [#224](https://github.com/MRiabov/robot_cleaner/pull/224) did
show reusable USD import, cached `.blend` files, aligned passes, and far cheaper
scene reuse than rebuilding Genesis, but not acceptable images: textures,
authored lighting, and shadows were disabled and the views were hard to read.

**Rejected:** Blender 5.2 with Eevee as the authoritative renderer for every
static review and data-adequacy source image, behind a prepare, render, release
lifecycle, with the simulator keeping physics, motion, and sensor capture.

2026-10-29

### 02. OpenUSD prims are read back once, not once per layer

**Decided:** each prim is read back from the OpenUSD stage once, and the ordered
list of prims is passed forward through the composition layers, so each layer
hashes and validates only the prims it adds. The resulting
`stage_inventory_digest` is byte-identical to a full readback. An OpenUSD stage
loaded from disk, with no list passed in, still gets the full readback, so a
tampered OpenUSD stage is still rejected.

**Why:** every vertex was being read back once per layer and twice per
validation. On a 2,134-prim, three-layer scene, authoring fell from 4.39 s to
2.41 s with the digest unchanged.

**Rejected:** a shared base layer with a per-scene delta, because terrain,
topology, and street context all vary by seed and would never be shared;
memoizing whole scenes, which helps only exact repeats.

2026-07-25

### 03. MuJoCo replaces Genesis as the simulator backend

**Decided:** MuJoCo (pinned at `3.17.0` when the dependency is added) owns
reset, stepping, and simulation time, behind the same simulator-neutral
contracts. It loads `p0_robot.urdf` through `MjSpec` and adds the free base and
actuators, then the passive stiffness, brush tufts, and collision filtering P0
needs, at build time. URDF is an import format for MuJoCo, not its native one:
the parser accepts a subset and does not schema-check it, so the URDF stays the
description source and every MuJoCo-only setting is added in the spec rather
than a second hand-maintained MJCF. The physics scene is built from
`ResidentialSceneSpec`, not from OpenUSD: the height field becomes an `hfield`,
boxes stay boxes, and prisms and roofs become convex meshes. A run may render
with MuJoCo's OpenGL viewer, with Filament, with Blender, or not at all, and the
renderer never changes simulated behaviour. Genesis is frozen and removed once
the cleaning and navigation reruns pass; [the ledger](../todo/README.md) holds
those steps.

**Why:** on the developer laptop, Genesis took 98.7-220.6 s to build a scene and
stepped below real time; MuJoCo compiled the same scenes in 4.4-7.4 ms and
stepped at 4.5-15x real time with the brush in contact, in about 129 MB
([CPU benchmark](experiments/2026-10-29-mujoco-cpu-benchmark.md)).

**Rejected:** optimizing Genesis further; Isaac Sim, which needs an NVIDIA GPU;
Drake, slower for the fidelity claimed; PyBullet, weaker contact.

Superseded in part 2026-10-31 by
[07](#07-the-stage-is-the-physics-input): the physics input is the
stage, not the specification.

2026-10-29

### 04. OpenUSD stays as the scene interchange format

**Decided:** OpenUSD stays, together with the prepare, render, and release
contract in `contracts/rendering/offline.py`.

**Why:** the USD export calls no Genesis API, so it survives the backend
change, and dropping it loses the review imagery for no structural gain.

**Rejected:** dropping USD, which loses the review imagery for no structural
gain.

2026-10-29

### 05. Blender is one optional renderer behind the render contract

**Decided:** Blender is one optional renderer behind the prepare, render, and
release contract, not the renderer. The render path is a `render` extra
(`usd-core`, `openimageio`).

**Why:** the renderer contract already exists, so a later renderer only has to
implement the same three steps.

**Rejected:** authoritative Blender
([01](#01-blender-is-not-the-authoritative-static-renderer)); a mandatory
renderer dependency.

2026-10-29

### 06. Rendering sidecar fields drop the Genesis prefix

**Decided:** the sidecar fields `genesis_entity_name` and `genesis_locator`
become `entity_name` and `entity_locator`, without aliases.

**Why:** the sidecar describes the rendering scene, not the simulator, and a
field name that names one backend would force every later renderer to carry it.

**Rejected:** keeping the `genesis_` prefix, which ties the sidecar to one
backend; aliases, which keep two names for one field.

2026-10-29

### 07. The stage is the physics input

**Decided:** a scene enters a simulator backend as its OpenUSD stage. The
backend imports that stage, and the stage carries the physics: `UsdPhysics` for
mass, inertia, joints, collision, and drives, and `mjcPhysics` for the settings
MuJoCo needs beyond it. `ResidentialSceneSpec` is the source the stage is
generated from, not a second physics input. The terrain height field is the one
native input, because no USD schema carries a height field; the backend builds
it from the height map the manifest records. Every other object physics uses is
a prim in the stage.

If a measured MuJoCo limitation blocks a faithful import — a height field, a
contact, an actuator, or an articulation that the importer cannot express — the
specification-built path is the fallback, and the switch is recorded here with
the measurement that forced it. Until that measurement exists, the second
derivation is not built.

**Why:** one artifact is both the review image and the simulated scene, so a
review cannot bless geometry that physics never used, and there is no
specification-versus-stage parity check to maintain. Genesis already loads the
stage, so this is the existing pipeline rather than a new one; MuJoCo `3.17.0`
imports USD through `UsdPhysics` and `mjcPhysics`, with the importer marked
experimental.

**Rejected as the default:** building physics from the specification with a
parity gate. It needs a second derivation and a check that cannot cover assets
held outside the stage, which is the current state of the O7 and O8 runtime
assets.

2026-10-31

## Open questions

- Does [05](#05-blender-is-one-optional-renderer-behind-the-render-contract)
  stand as its own entry? It states the consequence of
  [01](#01-blender-is-not-the-authoritative-static-renderer), and two entries
  for one decision is the duplication this file exists to prevent.
- Genesis is frozen until the cleaning and navigation reruns pass, but those
  reruns need the articulated robot that does not exist. Do the reruns happen on
  Genesis at all, or are they re-expressed on MuJoCo and Genesis deleted
  earlier?
- [03](#03-mujoco-replaces-genesis-as-the-simulator-backend) states the backend
  choice, URDF as the description source, and renderer freedom. Is that one
  decision with consequences, or three entries?

## Resolved questions

- Is a review render allowed to come from the OpenUSD stage while physics is
  built from the scene specification? If the two builders drift, a review shows
  geometry the solver never created; does the sidecar parity check prove they
  agree, or should the review render the physics scene?
  *Answered (owner, 2026-10-31):* physics is built from the stage, so there is
  one derivation and no parity check to prove;
  [07](#07-the-stage-is-the-physics-input) owns the answer.
