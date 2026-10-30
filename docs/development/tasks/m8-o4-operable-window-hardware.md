# M8 O4 Operable Window Hardware

Status: Implemented; dependent review pending
Owner: Codex
Branch: `feature/m8-o4-operable-windows`
Base: `feature/m8-o3-openings`

## Outcome

The O4 review scene contains recognisable Irish residential operating sections:
a narrow side-hung casement and a wider top-hung awning section within one
unevenly divided window, constrained by attached restrictor stays, plus a
vertically sliding sash running in its own track. An open section replaces its
closed pane under the same semantic identifier; it is never drawn as a second
panel over intact glazing. A separate fixed picture-and-sidelight window carries
reference-derived between-glass Georgian bars without splitting its cleanable
panes.

## Source Requirements

- Product requirement: [Residential operating environment](../../product/prd.md)
- Implementation milestone:
  [M8 O4 complex glazing](m8-implementation-tracker.md)
- Owning architecture:
  [Simulation architecture](../../software/simulation/architecture.md)
- Research input:
  [Window configuration requirements](../../research/procedural-environments/window-configuration-requirements.md)
- Related decisions: none; these are local O4 geometry and truth contracts.

## Dependencies

- O3 openings PR #143 must merge first. This dependent O4 branch must then be
  rebased onto `origin/main` before its own merge.

## In Scope

- Simulator-neutral mechanism state, limits, motion envelopes, and hardware IDs.
- Side-hung, top-hung, and vertical-sliding generated examples.
- Moving sash frames and attached restrictor or balance-channel geometry.
- Reference-derived, between-glass Georgian grid detail on fixed glazing.
- OpenUSD export, Genesis visual-review close-ups, tests, and review manifest.
- Deterministic closed-to-open MP4 clips and native-resolution frame strips for
  all three mechanisms.

## Out Of Scope

- Dynamic joints, force/friction simulation, collision, or contact evidence.
- Cleaning an open or moving window section.
- Tilt-and-turn, bottom-hung hopper, pivot, louvre, rooflight, or folding
  systems.
- Claiming O4 acceptance from this corrective slice alone.

## Contracts And Invariants

- Hinged state is expressed in degrees and cannot exceed either its declared
  mechanism limit or 90 degrees.
- Vertical-sash state is expressed as upward travel in metres and has no hinge
  rotation.
- An open pane keeps one stable semantic ID and occurs exactly once.
- Every open leaf has two known protected hardware objects.
- Hinged sashes occupy an outward Y track wholly ahead of the fixed frame, with
  a fixed four-sided rebate/channel showing where the sash seats when closed.
- Every window assembly containing an open section is excluded from the cleaning
  target denominator and labelled `do-not-clean`.
- Between-glass bars are stable-ID, non-colliding visual members parented to
  structural panes; they never create pane surfaces or cleaning obstacles.
- Review artifacts use `FAST_KINEMATIC_VISUAL`; they prove visual geometry,
  transforms, composition, and visibility only.

## Acceptance Scenarios

### Scenario: Hinged leaves open with their stays

- Given: the dedicated `dublin-operable-windows` profile.
- When: its side-hung and top-hung sections are compiled and rendered.
- Then: each original pane is replaced by one rotated leaf and moving sash
  frame, two attached stays span the fixed frame and open leaf, and its opening
  remains within the declared limit and 90-degree hard ceiling.

### Scenario: A sash opens vertically

- Given: the dedicated profile's upper centre sash window.
- When: its lower sash is opened.
- Then: that same pane ID translates upward in a separate track, remains
  unrotated, and has visible left and right balance channels.

### Scenario: Invalid mechanism truth fails closed

- Given: a hinged angle above its maximum or 90 degrees, excessive sash travel,
  incompatible hinge/style data, or a missing hardware reference.
- When: the scene contract is validated.
- Then: validation fails with an O4-specific reason.

## Model And Data Work

Not applicable. This task owns deterministic procedural geometry and visual
review evidence; it makes no model-backed policy or qualification claim.

## Required Verification

```bash
just check
just check-genesis-lifecycle
uv run --locked pytest -n 0 -q tests/environment_generation/test_operable_windows.py \
  tests/environment_generation/test_decorative_window_grids.py \
  tests/environment_generation/test_procedural_environment.py \
  tests/environment_generation/test_window_assemblies.py tests/environment_generation/test_complex_glazing.py
uv run --locked pytest -n 0 -q tests/genesis/environment/test_complex_glazing_review.py
```

## Demonstration Or Evaluation Artifacts

Render seed `801`, profile `dublin-operable-windows`, at 960 by 720. Inspect the
shaded, semantic-ID, collision-colour, normal, and edge passes, including
side-hung, top-hung, and vertical-sash close-ups. Record digests and the
explicit visual-only claim boundary in the O4 review manifest. The static
portfolio also includes a front-on `decorative-grid-closeup` proving the grid
remains aligned inside the fixed picture-and-sidelight glazing.

After the outward-track/rebate correction, the regenerated local render produced
85 diagnostic images plus the overview in 60.04 seconds with 924,620 KiB peak
RSS. Every image was inspected at its native 960-by-720 resolution. This is
development review evidence and is not an O4 acceptance verdict.

Record the motion portfolio with:

```bash
just render-dispatch render-m8-o4-operable-motion \
  artifacts/milestone-8/o4-final-window-motion-20260718 \
  '801 dublin-operable-windows \
  artifacts/milestone-8/o4-final-window-motion-20260718' remote 1 2
```

The three MP4s interpolate the exact scene pane, moving sash-frame, and stay
geometry in one built Genesis scene. They remain `FAST_KINEMATIC_VISUAL`
evidence: the clips demonstrate transforms and attachment visibility, not
physical joints, force, friction, collision, or contact.

The completed motion render produced three 48-frame, 960-by-720 MP4s and three
closed/mid/open frame strips in 24.84 seconds with 1,205,124 KiB peak RSS. Eight
evenly spaced decoded frames from each video and all three native-resolution
frame strips were visually inspected. No moving pane or sash-frame crossed the
fixed frame front plane; the rebate remained fixed and the restrictor stays
followed their leaf anchors.

The 2026-07-18 reference follow-up regenerated the native 960-by-720 static
portfolio at `/tmp/m8-o4-decorative-review-20260718-v2`: 18 views across five
passes plus the overview, for 91 digest-recorded images. The shaded,
semantic-ID, and collision-colour decorative-grid close-ups were inspected with
the side-hung, top-hung, and vertical-sash shaded close-ups. Ten decorative bar
IDs are visible and the collision pass classifies them as visual-only.

The final post-review correction uses 300 mm customer-house exterior walls and
160 mm-thick, 500 mm-deep stone sills derived from the wall depth. Their rear
bearing and exterior projection now cover the complete recessed lower-frame
depth, removing the wall strip exposed by oblique cameras. The motion recorder
also isolates one active mechanism per clip while keeping the other two closed,
so the narrow side-hung and wider awning sections cannot be visually confused.

Both final native-resolution portfolios were dispatched to the two isolated
Lightning CPU workers from source revision
`9a8d3dc3ef50ae4d076fd0f403d0e18086c11760`:

- `o4-final-window-review-20260718`: 18 views, five passes and one overview;
  5,944,700 bytes retrieved in 58.43 seconds, including 42.44 seconds for the
  remote recipe;
- `o4-final-window-motion-20260718`: three isolated 48-frame MP4s plus three
  frame strips; 1,509,240 bytes retrieved in 57.69 seconds, including 37.81
  seconds for the remote recipe.

The front, rear, left, right, north-east perspective, four window close-ups,
decorative semantic/collision passes and all three motion strips were inspected
at original detail. This remains `FAST_KINEMATIC_VISUAL` evidence; physics,
contact, cleaning and policy behavior are not evaluated.

## Documentation Impact

This task records the new operating-style truth and user corrections without
marking O4 accepted in the M8 tracker. The broader research checklist remains
open until the full O4 batch is accepted.

## Open Decisions And Escalation Points

None for this bounded corrective slice. Any request for dynamic joints, contact,
or cleaning eligibility would require a separately scoped simulation decision.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
