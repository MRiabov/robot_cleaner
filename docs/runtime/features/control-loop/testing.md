# Control loop testing

The end-to-end and integration tests for the control loop. Unit tests live
beside the code.

## E2E

### The policy observation carries no exact pose and no job specification

`tests/general/runtime/features/control_loop/test_policy_observation.py::test_policy_observation_rejects_truth_injection_and_invalid_channel_payload`

#### Setup

A calibrated fixture policy observation for one scene: identity digests,
calibration, localization estimate, measured robot values, and four channels.

#### Exercise

Add an exact simulated pose to the policy observation; then build one whose
occluded channel carries a reference and whose failed channel has no reason
code.

#### Verify

The pose field is refused, an unavailable channel cannot carry a reference, and
a failed channel or capture must carry a structured reason.

#### Mocked

Nothing. The data model and the fixture are real, and no paid external
dependency is involved.

### A synchronised frame is the only frame the policy receives

`tests/general/runtime/features/control_loop/test_policy_observation.py::test_policy_observation_rejects_mixed_time_available_channels`

`tests/general/runtime/features/control_loop/test_policy_observation.py::test_policy_observation_rejects_cross_frame_or_future_localization`

#### Setup

A fixture policy observation whose colour channel was captured at the policy
observation's simulation time.

#### Exercise

Move one available channel to a different capture time, then move the
localization estimate to a future time, then change the localization frame.

#### Verify

Each variant is refused: mixed available timestamps, a future localization, and
a frame that differs from the calibration's job site frame.

### A missing or failed channel is named and never filled

`tests/general/runtime/features/control_loop/test_observation_binding.py::test_capture_results_preserve_every_failure_state_and_derive_staleness`

#### Setup

One capture result per outcome: available, missing, occluded, unsupported, and
failed, plus a capture older than the freshness bound.

#### Exercise

Bind each capture into a channel.

#### Verify

Every unavailable channel keeps its own channel state and carries no value; the
failed one carries a reason code; the old capture becomes `STALE`. No channel
borrows another channel's frame.

## Integration

### A frame without the exact pose is bound from one sample

`tests/general/runtime/features/control_loop/test_observation_binding.py::test_binding_carries_exact_source_mapping_and_measured_state_without_pose`

#### Setup

A sensor frame over the runtime's measured robot values for one scene, with
every channel missing.

#### Exercise

Bind the frame into a policy observation and serialize it.

#### Verify

The identity, calibration, and measured robot values match the sample, and the
serialized policy observation holds no chassis position, quaternion, joint
limit, or water field.

### The loop keeps its two rates

Planned, in `tests/general/runtime/test_loop_cadence.py`.

#### Setup

A recording adapter that counts controller preparations, diagnostic transfers,
and safety reconciliations, over a 0.01-second timestep.

#### Exercise

Run 100 steps in the `development` profile and 100 steps in `production`.

#### Verify

Both runs prepare targets and reconcile safety 100 times; the development run
transfers and reconciles the diagnostic 10 times and the production run 100
times.

#### Mocked

The simulator backend, replaced by the recording adapter. The cadence rule is
simulator-neutral, so the test belongs in the general tier.

### Simulation time, not wall time, orders the episode trace

`tests/general/runtime/features/command_authorization/test_runtime_command_lifecycle.py::test_same_fixed_input_and_seed_produce_the_same_ordered_event_stream`

#### Setup

The same fixed seed and inputs, run twice, with no clock reads outside the
simulation clock.

#### Exercise

Compare the two ordered event streams, then compare a run with a different seed.

#### Verify

The same inputs produce identical ordered streams, and a different seed produces
a different one.
