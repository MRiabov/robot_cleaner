# Rendering

One render contract, several renderers. A review image, a perception frame, and
a published figure all come from the same three-step flow, and the flow never
changes what the simulator does.

## The contract

`OfflineRenderer` is a protocol with three named steps and a capability
description:

| Step | Takes | Returns |
| --- | --- | --- |
| `prepare` | a render scene package: geometry, materials, lighting, cameras, and the pass set | a prepared scene holding the renderer's own resources |
| `render` | a sample request: one camera, one frame, and the passes to emit | the images and their identities |
| `release` | the prepared scene | nothing; the resources are gone |

`RendererCapabilities` says which passes a renderer can emit and which it
cannot, so a caller learns that a depth pass is unsupported before it renders
and not after. `RenderPass` and `RenderTextureChannel` name the passes;
`RenderArtifact` and `RenderFailureCode` name what came back and why it did not.

The contract lives in
`src/robot_cleaner/simulation/infrastructure/rendering/offline.py`. It is the
reason a renderer can be replaced without touching a scenario. Callers ask
`create_offline_renderer` in `rendering/factory.py` for the configured backend
by name; they never construct a renderer class.

## What is drawn

`RenderScenePackage` is renderer-neutral: triangles, transforms, materials, the
lights, the cameras, and the coordinate frames. It is produced from the same
scene description the physics backend builds from, so the image and the physics
agree about where the house is.

OpenUSD is the interchange and delivery format
([simulation ADR 04](../simulation/ADR.md#04-openusd-stays-as-the-scene-interchange-format)).
The exporter writes one OpenUSD stage and a sidecar that maps every semantic id
to a prim. A renderer loads the OpenUSD stage; the physics backend does not,
because it builds its own physics scene from the scene specification
([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
The OpenUSD stage is exported one way and is never imported back into the
generator.

## The renderers

| Renderer | Status | Uses |
| --- | --- | --- |
| the simulator's own image output | the default for a quick check | a scene already built for physics |
| Blender | optional, behind the contract | static review and publication images |
| a headless OpenGL path | optional, behind the contract | depth, normal, and semantic passes at speed |

Blender is not the authority for review images
([simulation ADR 01](../simulation/ADR.md#01-blender-is-not-the-authoritative-static-renderer)).
It is one renderer that implements the three steps
([simulation ADR 05](../simulation/ADR.md#05-blender-is-one-optional-renderer-behind-the-render-contract)),
so a later renderer needs only the same three steps.

## A review needs the created geometry

A review of a scene object family, or of the robot, is a review of the geometry
the simulator actually created and a camera actually rendered. The canonical set
is an orthographic view, a perspective view, a scale reference, an edge view, a
normal view, a semantic view, a bounds view, a collision view, and the
task-specific views. A diagram, a projected bound, or an illustration drawn from
the same numbers is not a render and cannot stand in for one.

A change to the content revision or the renderer revision invalidates an earlier
review. Every batch of scene objects, and the final portfolio, get a second
review by a fresh reader or a person.

## Profiles and budgets

- **`ci_fast`** renders cheaper detail levels and cheaper material settings from
  the same realistic content. It never substitutes stylized or toy assets for
  them.
- **review** renders the accepted detail level for a person or an evaluator to
  look at.
- **perception** renders what a camera in the scene would see, with the channels
  a policy observation needs.

A render is a development or policy qualification output under `artifacts/`,
never a tracked file. A figure that a document publishes is a small re-encode
placed in that document's `images/` directory, under the size rules in
[the docs conventions](../docs-conventions.md#images).

Measure scene build, render, and encoding separately. A render whose cost is
mostly scene construction is a scene-building problem, and reporting one total
number hides it.

## What a render does not prove

A render is not a physics result. A picture of the robot in contact with glass
says nothing about contact force, stability, or motion; those need the measured
values from the simulator backend, recorded with their seed and revisions.
