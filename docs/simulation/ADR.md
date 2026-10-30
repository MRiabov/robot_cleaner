# Simulation decisions

Numbered decisions owned by the simulation epic. The entry format is in [the
docs conventions](../docs-conventions.md#decisions).

### 01. Blender is not the authoritative static renderer

**Decided:** Blender is not the authority for static review or data-adequacy
images, and this entry is kept so it is not reopened.
[04](#04-openusd-stays-and-the-renderer-is-replaceable) keeps the
renderer-neutral lifecycle and OpenUSD; Blender is one optional renderer behind
them.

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
`stage_inventory_digest` is byte-identical to a full readback. A stage loaded
from disk, with no list passed in, still gets the full readback, so a tampered
stage is still rejected.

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
needs, at build time. The physics scene is built from `ResidentialSceneSpec`,
not from OpenUSD: the height field becomes an `hfield`, boxes stay boxes, and
prisms and roofs become convex meshes. A run may render with MuJoCo's OpenGL
viewer, with Filament, with Blender, or not at all, and the renderer never
changes simulated behaviour. Genesis is frozen and removed once the cleaning and
navigation reruns pass; [the ledger](../todo/README.md) holds those steps.

**Why:** on the developer laptop, Genesis took 98.7-220.6 s to build a scene and
stepped below real time; MuJoCo compiled the same scenes in 4.4-7.4 ms and
stepped at 4.5-15x real time with the brush in contact, in about 129 MB
([CPU benchmark](../development/mujoco-cpu-benchmark.md)).

**Rejected:** optimizing Genesis further; Isaac Sim, which needs an NVIDIA GPU;
Drake, slower for the fidelity claimed; PyBullet, weaker contact.

2026-10-29

### 04. OpenUSD stays, and the renderer is replaceable

**Decided:** OpenUSD, and the prepare, render, and release contract in
`contracts/rendering/offline.py`, stay. Blender is one optional renderer behind
that contract, not the renderer. `usd-core` and `openimageio` form a `render`
extra, and the sidecar fields `genesis_entity_name` and `genesis_locator`
become `entity_name` and `entity_locator`.

**Why:** the USD export calls no Genesis API, so the renderer boundary already
exists, and a later renderer only has to implement the same three steps.

**Rejected:** authoritative Blender
([01](#01-blender-is-not-the-authoritative-static-renderer)); dropping USD and
Blender, which loses the review imagery for no structural gain.

2026-10-29
