# Simulation decisions

Numbered decisions owned by the simulation epic. The entry format is in [the
docs conventions](../docs-conventions.md#decisions).

### 0001. Blender is not the authoritative static renderer

**Rejected:** 2026-10-29; the proposal is kept so it is not proposed again.
Blender 5.2 with Eevee would have become the authoritative renderer for every
static review and data-adequacy source image, behind a prepare, render, release
lifecycle, with the simulator keeping physics, motion, and sensor capture. Draft
PR [#224](https://github.com/MRiabov/robot_cleaner/pull/224) showed reusable USD
import, cached `.blend` files, aligned passes, and far cheaper scene reuse than
rebuilding Genesis, but not acceptable images: textures, authored lighting, and
shadows were disabled and the views were hard to read.

**Why:** authority would add a Blender-versus-simulator parity
corpus and an external executable to the acceptance path, and nothing in it
needs one.
[0004](#0004-openusd-stays-behind-a-renderer-neutral-offline-lifecycle) keeps
the renderer-neutral lifecycle and OpenUSD.

2026-07-23

### 0002. The OpenUSD stage inventory is read once and carried across layers

**Decided:** each authored prim is read back from the OpenUSD stage once; an
ordered inventory is carried across composition layers, so each layer hashes and
validates only its new prims. The resulting `stage_inventory_digest` is
byte-identical to a full readback. A caller that passes no inventory, such as a
stage loaded from disk, still gets the full readback, so a tampered stage is
still rejected.

**Why:** the cost was re-reading every vertex once per layer and twice per
validation; on a 2,134-object, three-layer scene authoring fell from 4.39 s to
2.41 s with the digest unchanged.

**Rejected:** a shared base layer with a per-scene delta, because terrain,
topology, and street context all vary by seed and would never be shared;
memoizing whole scenes, which helps only exact repeats.

2026-07-25

### 0003. MuJoCo replaces Genesis as the simulator backend

**Decided:** MuJoCo (`mujoco==3.17.0`) owns reset, stepping, and simulation
time, behind the same simulator-neutral contracts. It loads `p0_robot.urdf`
through `MjSpec` and adds the free base, actuators, passive stiffness, brush
tufts, and collision filtering at build time. The physics scene is built from
`ResidentialSceneSpec`, not from OpenUSD: the height field becomes an `hfield`,
boxes stay boxes, prisms and roofs become convex meshes. The camera renderer is
chosen per run (`none`, MuJoCo OpenGL, Filament, or Blender) and never changes
simulated behaviour. Genesis is frozen and removed once the cleaning and
navigation reruns pass; [the ledger](../todo/README.md) holds those steps.

**Why:** on the developer laptop, Genesis took 99-221 s to build a scene and
stepped below real time; MuJoCo compiled the same scenes in 4-7 ms and stepped
at 4.5-15x real time with the brush in contact, in about 129 MB.

**Rejected:** optimizing Genesis further; Isaac Sim, which needs an NVIDIA GPU;
Drake, slower for the fidelity claimed; PyBullet, weaker contact.

2026-10-29

### 0004. OpenUSD stays, behind a renderer-neutral offline lifecycle

**Decided:** OpenUSD and the prepare, render, release contract in
`contracts/rendering/offline.py` stay; Blender is one optional implementation
behind it. `usd-core` and `openimageio` form a `render` extra, and the sidecar
fields `genesis_entity_name` and `genesis_locator` become `entity_name` and
`entity_locator`.

**Why:** the USD export calls no Genesis API, so the renderer boundary already
exists and a later renderer implements the same three calls.

**Rejected:** authoritative Blender
([0001](#0001-blender-is-not-the-authoritative-static-renderer)); dropping USD
and Blender, which loses the review imagery for no structural gain.

2026-10-29
