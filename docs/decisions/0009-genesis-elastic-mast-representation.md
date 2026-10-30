# 0009: Use A Passive Reduced Rigid Beam For The P0 Elastic Mast

Status: Accepted; simulator-specific parts superseded by
[0018](0018-mujoco-simulation-backend.md) (the reduced rigid beam stands,
expressed as MuJoCo passive hinge stiffness and damping) Date: 2026-07-16 Owner:
Maksym Riabov Related requirements: `ARM-013`, `M3-R1/R3E` Related architecture:
[Simulation architecture](../software/simulation/architecture.md),
[hardware architecture](../hardware/architecture.md) Related pull requests:
[#123](https://github.com/MRiabov/robot_cleaner/pull/123)

## Context

The rigid telescopic links delivered by R1 preserve the robot silhouette,
collision envelope, and extension coordinate, but cannot predict the cleaning
head's load-dependent displacement at long reach. R3E needs passive bending in
both transverse axes, a collision-bearing three-dimensional mast, a rigid-head
attachment, damped recovery, and simulator-neutral observations on the P0 CPU
path. It must not assign bend coordinates or imply that preliminary composite
dimensions are a production design.

The physical input remains incomplete. The selected `m3-r3e-reduced-beam-v1`
reference therefore represents five `1.5 m` pultruded tubes with outside
diameters `50, 44, 38, 32, 26 mm`, `1.0 mm` wall, `125 GPa` effective
longitudinal/bending modulus, and `1550 kg/m3` density. At full extension each
successive tube starts `1.25 m` farther from the root, retaining `0.25 m`
overlap and producing the documented `6.5 m` reach. Tube material sums to
`1.351 kg`; the represented pole assembly is scaled to the existing `1.5 kg`
lightweight reference, with a separate `0.5 kg` rigid head payload.

Those modulus, density, diameter, and wall assumptions lie within published
pultruded tube ranges. Exel describes high-reach cleaning applications, typical
`1.0-1.5 mm` walls, `125-175 GPa` longitudinal modulus, and `1.55 g/cm3` density
in its
[tube guide](https://exelcomposites.com/wp-content/uploads/2024/11/Exel-Composites-Tubes.pdf).
Its
[Crosslite data](https://exelcomposites.com/wp-content/uploads/2020/03/CROSSLITE.pdf)
also covers `10-60 mm` outside diameters and `1-2 mm` typical walls. Rock West's
[telescoping tube assembly drawing](https://www.rockwestcomposites.com/on/demandware.static/-/Sites-rwc-master-catalog/default/dwb60e742b/downloads/INFINITubeTW_Fully_Assembled_Set_Drawing.PDF)
provides an independent example of nested carbon-tube diameters and sub-
millimetre-to-millimetre walls. These are provenance bounds, not a supplier or
laminate selection.

## Decision Drivers

- Preserve load-dependent 3D head translation and two-axis bending.
- Keep visible and collision geometry attached to the mechanical state.
- Use Genesis-native passive forces rather than prescribed deformation.
- Recover to gravity equilibrium with finite, bounded damping.
- Run contracted, intermediate, and full-reach cases affordably on CPU.
- Keep a simulator-neutral observation and structured fault boundary.

## Considered Options

### Option 1: One-Dimensional Euler-Bernoulli Beam

A stepped-beam integral cheaply predicts transverse tip displacement while
accounting for tube overlap. At `6.5 m`, the versioned `5 N` tip-load reference
is `0.1127 m`. This is retained as an independent numerical oracle. By itself,
however, it has no Genesis collision body, head attachment, contact response,
or time-domain recovery. Making a separate 3D object follow its analytical
state would introduce another coupling implementation and collision authority.

### Option 2: Reduced Rigid Beam With Passive Compliant Joints

Split the represented length into nominal `0.25 m` collision-bearing cylinders.
Each station has orthogonal revolute joints. Genesis passive stiffness is
`EI/h`; damping is `2 zeta sqrt(k J_downstream)` using the represented
downstream segment and head inertia. Gravity and external loads act through
rigid dynamics and generalized forces. No elastic position target or state
assignment is used.

The fixed seed uses six segments contracted, sixteen at intermediate reach, and
twenty-six at full reach. Keeping nominal element length fixed avoids the
unstable stiffness increase caused by compressing all 26 elements into the
contracted `1.5 m` pole. A `0.70` modal damping estimate at `0.002 s` timestep
settles the full-reach `5 N` case to `0.1256 m` measured displacement, within
12% of the analytical reference, and returns within `0.00014 m` of gravity
equilibrium after five seconds.

The focused timestep study measured `0.125594`, `0.125598`, and `0.125604 m`
loaded displacement at `0.001`, `0.002`, and `0.004 s` respectively. Recovery
error stayed between `0.000125` and `0.000136 m`, so the accepted midpoint is
not hiding timestep-sensitive motion.

### Option 3: Genesis-Native FEM Body

Genesis 1.2.2 supports FEM elastic tetrahedra and vertex constraints to a rigid
link, as documented by its
[FEM solver API](https://genesis-world.readthedocs.io/en/v1.2.2/api_reference/engine/solvers/fem_solver.html).
A direct CPU prototype with 435 tetrahedra and 95 vertices required more than
90 seconds for three simulated seconds of gravity settling. The pinned release
also cannot tetrahedralize the required cylinder morph, so the prototype used a
homogeneous square equivalent that lost hollow stepped geometry. Adding a
rigid head, telescope overlap, and collision/contact coupling would increase
cost and complexity rather than close those gaps.

## Decision

Use Option 2 for the P0 R3E mechanical abstraction. Retain Option 1 as the
independent static tip-deflection oracle. Do not put the native FEM prototype
in CI or call it the accepted mast.

The accepted P0 envelope is a `5 N` reference load and `10 N` maximum validated
lateral load, `0.35 m` maximum head displacement, `0.08 rad/m` maximum reduced
curvature, and return within `0.010 m` with less than `0.010 m/s` residual head
speed after five seconds. Invalid input, a load above the envelope, excessive
deformation, non-finite state, or non-recovery produces a named fail-closed
fault. These bounds are simulation acceptance thresholds, not physical safe
working loads.

## Consequences

### Positive

- The head and collision geometry move with one Genesis mechanical state.
- Both transverse directions exist at every reduced station.
- The same overlap model owns analytical stiffness and Genesis spring inputs.
- Runtime and policy can consume aggregate observations without Genesis indexes.
- The fixed-seed three-extension sequence completes in tens of seconds on CPU.

### Negative Or Cost

- Circular cross sections are treated as isotropic Euler-Bernoulli bending;
  shear, laminate anisotropy, ovalisation, buckling, collar play, and local
  stress are not represented.
- Distributed hose, cable, wind, brush-contact, and collar loads require later
  load producers; R3E currently proves gravity, rigid head, and bounded lateral
  reference load mechanics directly.
- R5 still binds the rigid articulated telescope. R5E must map the accepted
  reduction into a fixed-topology articulated robot and combine it with brush
  contact before R6 scenario acceptance.
- Estimated dimensions and damping must not be used for physical design or
  stability certification.

### Follow-Up Work

- Bind the neutral observation and fault contract at the R5E stability/runtime
  boundary without exposing local joint indexes.
- Attach representative hose, contact, and distributed lateral load producers.
- Complete the fixed-topology articulated/elastic/R4 combination in R5E, then
  rerun M5/M7 motion-backed acceptance in R6.
- For R5E's quoted `5 kg` powered cable-mast case, retain this decision's
  overlap equations but use the separately versioned `2.0 mm` wall section and
  distributed cable/drive mass recorded in the hardware architecture. Do not
  relabel the `1.5 kg` unpowered reference as the powered assembly.
- Replace estimates with tube coupons, stage masses, collars, payload, hose,
  and damping measurements before physical-readiness claims.

## Validation And Revisit Trigger

The reproducible `scripts/robot/evaluate_genesis_elastic_mast.py` run must pass
at contracted, intermediate, and full reach and preserve its actual-physics
render sequence. Revisit the representation if timestep variation materially
changes bounded response, measured tube/head response differs by more than 20%,
the R6 combined brush/contact scene cannot meet CPU or stability bounds,
collision geometry separates from the mechanical centreline, or a later Genesis
release makes the stepped hollow FEM alternative comparably cheap and coherent.
