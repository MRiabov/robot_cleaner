# 0019: Compile Reset Support Into The Native Terrain

Status: Accepted
Date: 2026-07-22
Owner: Maksym Riabov
Related requirements: `ENV-012`, `M8-FINAL`
Related architecture: [Simulation architecture](../software/simulation/architecture.md)

## Context

The neutral task contract fixes the default reset XY and yaw before the final
Genesis terrain lattice is materialized. Seeded relief can make the four wheel
samples at that exact pose non-coplanar. Frozen ENV-012 unit 226 exposed a
15 mm wheel gap against the existing 10 mm reset limit. Moving the authored
spawn changes task truth, relaxing the limit weakens reset safety, and adding a
support box would violate the single-terrain contract.

## Decision

Terrain adapter revision `m8-o1-genesis-terrain-v11` compiles a small level
support patch around each authored reset pose directly into the sole native
height field. The core covers the represented wheelbase and track with a
0.35 m sampling margin and blends back into the seeded field over 0.50 m using
smoothstep. Its elevation is the existing terrain sample at the reset centre.

The authored XY and yaw remain unchanged. Runtime materialization derives only
the supported Z, roll and pitch from the compiled field. The patch changes the
terrain digest and therefore cannot be added after qualification evidence is
frozen.

## Consequences

Reset support remains deterministic and uses no hidden plane, box or second
collider. The bounded patch slightly reduces local relief at the declared robot
start and must remain visible in ordinary scene review.

## Validation

The frozen unit-226 regression must preserve route/task identity and authored
spawn XY while producing four wheel gaps at or below the existing 10 mm limit.
