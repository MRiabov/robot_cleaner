# Geometry primitives

The shapes every epic composes from. A primitive is a plain typed data model,
not one with behaviour: it says what the shape is, and nothing about a
cleaning robot.

## The primitives

| Primitive | What it is | Fields |
| --- | --- | --- |
| `Vec3` | a Cartesian point or free vector in metres | `x_m`, `y_m`, `z_m` |
| `Point2D` | a ground-plane point in metres | `x_m`, `y_m` |
| `Point3D` | a point with a height, in metres | `x_m`, `y_m`, `z_m` |
| `Polygon2D` | a simple closed region | `vertices`, an ordered tuple of `Point2D`, at least three, without repeats |
| `Bounds3D` | an axis-aligned box | `minimum` and `maximum` as `Vec3` |
| `OrientedBox` | a local box placed by a transform | `size_x_m`, `size_y_m`, `size_z_m`, and `transform` as `Transform3D` |
| `Transform3D` | a fixed-axis XYZ local-to-parent rotation, `Rz(yaw) * Ry(pitch) * Rx(roll)`, and translation | `translation` as `Vec3`, `roll_deg`, `pitch_deg`, `yaw_deg` |

A coordinate frame is named by the data model that carries the primitive, not by
the primitive itself: a site-frame point and a robot-frame point are both `Vec3`
or `Point2D` fields with a different meaning.

## Ownership

The shape is shared; the descriptor of one scene object is published by the
content feature that creates it. `SceneObject` and `ResidentialSceneSpec` are
published by [the scene](../../../simulation/scene/architecture.md); a pane,
plinth, or elevation names its own descriptor in its feature's `data-models.md`.

## Rules

- A primitive is a plain typed data model, not one with behaviour.
- A primitive is not validated at an interface; the interface that accepts one
  validates its own data model.
- Wrapping data in a primitive is not a refactor. Moving a name here is a
  decision about ownership, and the owner is whoever must keep it true.

## Read next

- [The glossary](../../../glossary.md#geometry-primitive)
- [The data-model index](../../../general-architecture/data-models.md)
