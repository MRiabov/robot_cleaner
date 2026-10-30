# Agent Task: Preliminary Base Internal Mass Layout

Status: Study complete; supplier and measured inputs pending
Owner: Maksym Riabov
Branch: `feature/base-internal-mass-layout`
Base: `origin/main`

## Outcome

Produce a reproducible packaging and mass-balance concept for the approximately
`750 mm x 400 mm` robot chassis. The study must locate the battery, `10 L`
reserve tank, drive motors, yaw drive, extension drive, elevation actuator,
stabilizers, pump, compute, and power electronics; estimate a four-hour battery;
and expose empty, half-full, full, and mast-attached centre-of-mass outcomes.

This is a P2 design study. It does not select a purchasable battery, release a
fabrication drawing, validate thermal performance, or change P0 software-policy
qualification.

## Source Requirements

- Product requirements: `PWR-001` through `PWR-005`, `PHY-001` through
  `PHY-003`, and `PHY-008`.
- Implementation milestone: hardware Phase H0 rebaseline and mass budget.
- Owning architecture: hardware architecture Sections 4, 6, 9, and 10.
- Related decisions:
  [stability ADR 01](../../runtime/features/stability/ADR.md#01-stability-is-a-signed-moment-about-every-support-edge)
  supplies the signed support-edge convention used for context, but this study
  is not stability qualification.

## Dependencies

- Existing approximate `750 mm x 400 mm` chassis envelope and `60 mm` ground
  clearance.
- Existing `24 V` prototype-bus direction, four-hour runtime target, `10 L`
  access-reserve tank candidate, four-wheel drive, rear-offset yaw axis, and
  two front stabilizers.
- Primary vehicle-fed water enters through a hose connection at the rear of the
  robot; the onboard tank is an access reserve rather than the normal supply.
- Supplier drawings and measured duty cycles are not yet available. Every
  undocumented dimension and mass is therefore an explicit study assumption.

## In Scope

- One versioned JSON source containing component envelopes, provisional masses,
  locations, battery assumptions, power duty cycles, and tank parameters.
- A reproducible GLB model, dimensioned PNG drawings, numerical analysis, and a
  LaTeX/PDF engineering report. The route-energy case uses three equal
  operator-swappable cartridges with one installed at a time.
- Static centre-of-mass and front/rear axle-load sensitivity at empty, half,
  and full tank states.
- Preliminary packaging and thermal zoning recommendations.

## Out Of Scope

- Production CAD, structural analysis, CFD/thermal qualification, wiring,
  plumbing detail, cell interconnect design, BMS firmware, procurement,
  certification, enclosure ingress testing, or a physical build.
- Replacing the Genesis URDF mass properties or P0 stability parameters.
- Claiming the current dry/wet mass requirements are achieved.

## Contracts And Invariants

- Coordinates use robot `+X` forward, `+Y` left, and `+Z` up; dimensions are
  metres and masses are kilograms.
- The installed battery cartridge and water mass remain laterally centred and
  below the electronics tray.
- Tank fill must not move the base centre of mass outside the wheelbase.
- The tank is physically separated from the dry power/electronics bay.
- The rear hose coupling and protected internal supply path remain outside the
  rear-centre battery extraction envelope and route only through the wet zone.
- The supply manifold fails closed and prevents uncontrolled tank backfill,
  reverse flow, or external pressure reaching a tank not rated for it.
- The yaw drive rejects a packaging concept without an upward conductive heat
  path and temperature sensing.
- Battery energy sizing retains 20% operational reserve at 85% end-of-life
  capacity under the documented duty-cycle assumptions. Cartridge exchange is
  not hot-swap: it occurs only between jobs or in a safe pause after contactors
  open and the robot powers down, followed by restart/readiness checks.

## Acceptance Scenarios

### Scenario: empty-to-full tank trim remains bounded

- Given the recommended component layout,
- when tank fill varies from 0% to 100%,
- then the calculated base centre remains between the axles and the intentional
  rear-starboard plumbing keeps lateral centre-of-mass offset below `5 mm`.

### Scenario: four-hour battery estimate is not optimistic

- Given the versioned load/duty assumptions,
- when four-hour energy is calculated,
- then three `256 Wh` cartridges together exceed the route requirement after
  20% reserve and 15% end-of-life capacity loss, while only one cartridge mass
  is installed on the robot.

### Scenario: invalid tank fraction fails

- Given a tank fill outside `[0, 1]`,
- when scenario mass properties are requested,
- then the analysis rejects the input instead of extrapolating silently.

### Scenario: rear vehicle hose does not compromise service access

- Given the rear-centre battery drawer and rear-starboard vehicle-hose inlet,
- when the cartridge is exchanged or the robot is supplied from the vehicle,
- then the modeled inlet/conduit clears the drawer and rear motor, terminates
  in the wet-bay changeover manifold, and does not cross the dry electronics
  zone.

## Model And Data Work

Not applicable. The study is deterministic packaging and arithmetic, not an ML
responsibility.

## Required Verification

```bash
just development-dispatch 'just check'
just development-dispatch 'uv run --locked pytest -q tests/general/tooling/test_base_internal_layout_study.py'
```

Additional verification:

- Regenerate all outputs with `uv run --locked python
  scripts/hardware/render_base_internal_layout.py`.
- Compile the LaTeX report twice with `pdflatex`.
- Render every PDF page with Poppler and visually inspect it at full resolution.

## Demonstration Or Evaluation Artifacts

- Source layout:
  `docs/research/hardware/base-internal-mass-layout/layout-v0.json`
- Generated model and drawings:
  `docs/research/hardware/base-internal-mass-layout/generated/`
- LaTeX source and compiled report: `output/pdf/`

## Documentation Impact

The research report records a non-binding concept. The canonical hardware
architecture remains accurate because it already requires the mass budget and
explicitly defers supplier selection and physical validation.

## Open Decisions And Escalation Points

- Obtain actuator, motor, pump, and battery supplier drawings and measured
  power traces before freezing the envelope.
- Decide whether `PHY-001/PHY-002` are revised or whether further mechanism
  simplification is required. The three-cartridge architecture reduces
  installed battery mass but still does not meet the less-than-`10 kg` dry
  chassis target.
- A battery engineer must approve each 8S cartridge, its BMS, fusing, keyed
  blind-mate connector, interlock, service disconnect, isolation and
  certification approach before procurement or fabrication.

## Completion Checklist

- [x] Observable study outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Demonstration artifacts are reproducible.
- [x] Canonical documentation remains accurate.
- [x] No physical hardware implementation is included.
