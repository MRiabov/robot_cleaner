# Stability testing

The end-to-end and integration tests for stability. Unit tests live beside the
code.

## E2E

### A signed edge margin matches a hand-calculated fixture

`tests/general/runtime/features/stability/test_stability_policy.py::test_hand_calculated_symmetric_fixture_matches_signed_edge_margin`

#### Setup

A symmetric support polygon, `12 kg` at its centre, and a wind-free load.

#### Exercise

Evaluate the assessment.

#### Verify

Each of the four edges reports `1.5267 g`, which is `g·d/h` for `d = 1 m` and
`h = 0.655 m`; the reported margin is `1.4267 g` after the `0.10 g`
requirement, a limiting support edge is named, and no reason is reported.

#### Mocked

Nothing. The evaluator and the parameter set are real, and no paid external
dependency is involved.

### A forward mast is limited by the front support edge

`tests/general/runtime/features/stability/test_stability_policy.py::test_the_front_edge_limits_a_pose_that_reaches_forward`

#### Setup

The symmetric fixture with its mast extended `5 m` horizontally, which moves the
centre of mass toward the front edge.

#### Exercise

Evaluate the assessment and read the centre of mass.

#### Verify

The limiting edge is the front pair, and its available acceleration equals
`(1 m - centre-of-mass x) / centre-of-mass height` in `g`, so the reported
margin is the front edge's own calculation rather than a polygon-wide average.

### PHY-011: a stale, unloaded, or over-sloped input refuses the pose

`tests/general/runtime/features/stability/test_stability_policy.py::test_stale_or_insufficient_safety_inputs_fail_closed`

#### Setup

A safe baseline assessment, then four variants: a wind measurement older than
the freshness bound, a support measurement older than it, a front outrigger at
`0 N`, and a roll slope of `0.2 rad`.

#### Exercise

Evaluate each variant.

#### Verify

Each returns the matching reason — `STALE_WIND`, `STALE_SUPPORT_LOAD`,
`INSUFFICIENT_SUPPORT_LOAD`, or `UNSAFE_SLOPE` — with `stable_now` and
`safe_to_clean` false and the extension limit at zero.

#### Fail

An evaluator that assumed an unmeasured support carried its share, or that
treated a stale measurement as current, would pass with a usable margin.

### A stale or excessive measured tilt refuses the pose

`tests/general/runtime/features/stability/test_stability_policy.py::test_stale_or_excessive_tilt_fails_closed`

#### Setup

A safe baseline assessment on a level chassis, then three variants: a tilt
measurement older than the `0.1 s` bound, a measured pitch of `0.2 rad`, and a
measured roll of `0.2 rad`.

#### Exercise

Evaluate each variant, then evaluate the baseline again with a measured pitch of
`0.11 rad` and a full-extension pose.

#### Verify

The stale measurement returns `STALE_TILT`; the two over-slope measurements
return `UNSAFE_SLOPE`; each has `stable_now` and `safe_to_clean` false with the
extension limit at zero. The `0.11 rad` pitch is accepted, and its margin
differs from the level chassis at the same pose with the same support loads and
wind, so the gate is reading the measurement rather than the prior.

#### Fail

An evaluator that read the terrain slope instead of the measurement, or that
treated a stale tilt as current, would report a level stance the machine is not
in.

### A negative margin refuses the pose and names the edge

`tests/general/runtime/features/stability/test_stability_policy.py::test_negative_margin_fails_closed_with_zero_operating_limits`

#### Setup

A stable pose under a `300 N` lateral mean wind.

#### Exercise

Evaluate the assessment.

#### Verify

`NEGATIVE_MARGIN` is among the reasons, `stable_now`, `safe_to_move`, and
`safe_to_clean` are false, and the extension, yaw, and elevation limits are all
zero.

### MOB-009: the mobility envelope limits extension independently of the margin

`tests/general/runtime/features/stability/test_stability_policy.py::test_safe_to_move_requires_the_mobility_extension_envelope`

#### Setup

The safe baseline pose at a mobility extension, and the same pose at `1.0 m`
extension.

#### Exercise

Evaluate both assessments.

#### Verify

The first is stable and safe to move. The second is still stable but is not safe
to move, because the extension is outside the mobility envelope.

### A stronger adverse force cannot improve the margin

`tests/general/runtime/features/stability/test_stability_policy.py::test_increasing_adverse_lateral_force_cannot_improve_margin`

#### Setup

A generated pair of same-direction lateral wind forces, where the second is the
first plus a non-negative increment.

#### Exercise

Evaluate the assessment for each force.

#### Verify

The margin of the stronger wind is never greater than the margin of the weaker
one, so no gust reads as safer than calm air.

### A reported yaw limit holds in both directions

`tests/general/runtime/features/stability/test_stability_policy.py::test_reported_yaw_limit_is_symmetric_under_lateral_wind`

#### Setup

A `20 N` lateral mean wind and the yaw limit the assessment reports.

#### Exercise

Evaluate the pose at the reported yaw and at its negative.

#### Verify

Both poses are stable, so the reported limit is usable in either direction
rather than only the one the wind favours.

## Integration

### The fixed wind profiles repeat to the same force

`tests/general/runtime/features/stability/test_stability_policy.py::test_required_wind_profiles_are_deterministic`

#### Setup

The mean, ramp, step, repeated, and direction-reversal profiles with fixed
parameters and timestamps.

#### Exercise

Sample each profile at its named simulation time.

#### Verify

Each profile produces its expected horizontal force and a zero lateral
component, so the profile shapes are reproducible from their parameters.

### The review figures come from the parameter set they claim

`tests/general/runtime/features/stability/test_stability_review_artifacts.py::test_fixed_seed_review_bundle_contains_safe_and_rejected_evidence`

#### Setup

The fixed-seed review manifest and the checked-in parameter set, written to a
temporary directory.

#### Exercise

Generate the scenario images, the margin plot, and the summary rows.

#### Verify

The summary holds one row per scenario with its seed, parameter revision, pose,
margin, and reason codes; the nominal scenario is safe to clean, the wind
scenario reports `NEGATIVE_MARGIN`, and the stale-support scenario reports
`STALE_SUPPORT_LOAD`. Each scenario image and the margin plot is a PNG of at
least `1000` by `500` pixels.

#### Teardown

The temporary directory is removed by the test fixture.

### PHY-010: the mast mass centre is the first moment of its sections

`tests/general/runtime/features/stability/test_stability_policy.py::test_the_mast_mass_centre_is_the_first_moment_of_its_sections`

#### Setup

A `4.5 kg` mast of four `1.25 m` sections at `0.72`, `1.08`, `1.26`, and
`1.44 kg` from the top down, as
[hardware ADR 11](../../../hardware/ADR.md#11-the-mast-extends-sequentially)
records it.

#### Exercise

Compute the mass centre at a `1.25 m` extension and at `2.8 m`.

#### Verify

At `1.25 m` only the topmost, lightest section has moved, so the centre is
`0.95 m`; at `2.8 m` it is `1.654 m`. Both sit below one point mass at half the
extended length, which is the approximation the decision replaced.
