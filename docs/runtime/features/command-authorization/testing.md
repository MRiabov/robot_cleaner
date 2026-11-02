# Command authorization testing

The end-to-end and integration tests for command authorization. Unit tests live
beside the code. A test whose heading says planned does not exist yet; it names
the module it will live in.

## E2E

### MOB-009: drive, mast, and water never cross physical modes

`tests/general/runtime/features/command_authorization/test_safety_authority.py::test_cross_mode_drive_mast_and_water_commands_never_reach_adapter`

#### Setup

A `RuntimeController` over `FakeEnvironment` and `FakeSimulationClock`, booted
to `MANUAL` and entered into `MOBILITY`, with a fresh `SafetyInputs`.

#### Exercise

Submit a mast-position and a water request in `MOBILITY`; then move to
`MAST_OPERATION` and submit a drive request.

#### Verify

Each returns `INVALID_PHYSICAL_MODE`, and the fake adapter's mast, water, and
drive lists stay empty.

#### Mocked

The simulator backend, replaced by `FakeEnvironment`; no scene is built, so this
proves the authority path and not the machine.

### MOB-009 and ARM-011: an actuator precondition refuses before the adapter

Planned, beside the existing authority tests in
`tests/general/runtime/features/command_authorization/test_safety_authority.py`.

#### Setup

One runtime in `MOBILITY` with the mast parked, the head secured, one outrigger
still reported deployed, and every other precondition satisfied; then a runtime
in `MAST_OPERATION` with a stationary chassis, engaged drive hold, both
outriggers deployed, and `40 N` on one of them.

#### Exercise

Submit a `DriveVelocityCommand` to the first and a non-zero
`MastVelocityCommand` to the second; then raise the support load above `50 N`
and submit the next mast sequence.

#### Verify

The drive request returns `DRIVE_PRECONDITION_FAILED` and the mast request
`MAST_PRECONDITION_FAILED`, and neither reaches the adapter. The retried mast
request with a sufficient load is accepted, and the adapter receives exactly
one mast-velocity request.

### ROB-007: a missing, stale, or excessive measured tilt refuses mast operation

`tests/general/runtime/features/command_authorization/test_safety_authority.py::test_a_stale_missing_or_unsafe_tilt_refuses_mast_operation`

#### Setup

A runtime in `MAST_OPERATION` with the stationary, held, and loaded support
preconditions satisfied and a current level tilt.

#### Exercise

Replace the safety input with a tilt observed `0.2 s` ago, then with no tilt
sample, then with a `0.2 rad` roll; submit the same mast sequence each time.

#### Verify

The three requests return `STALE_TILT`, `MISSING_TILT`, and `UNSAFE_TILT`
respectively, and none reaches the adapter.

#### Fail

A gate that defaulted to a level chassis, or that read the tilt without its
freshness, would accept a stance the machine is not in.

### AUT-002: the emergency stop preempts every actuator path and workflow state

`tests/general/runtime/features/command_authorization/test_safety_authority.py::test_e_stop_preempts_every_actuator_path_and_explicit_reset_is_required`

`tests/general/runtime/features/command_authorization/test_safety_authority.py::test_e_stop_preempts_each_workflow_state`

#### Setup

A runtime in `MOBILITY` with the emergency stop asserted, and a runtime in each
workflow state except `E_STOP`.

#### Exercise

Submit drive, mast-position, and water requests, reset the emergency stop, then
assert the stop from every other workflow state.

#### Verify

Each request returns `E_STOP_ACTIVE`, the adapter has halted at least once, the
reset returns the workflow to `DISABLED`, and the stop reaches `E_STOP` from
every starting workflow state.

### Stale freshness and a lost control source leave the last motion stopped

`tests/general/runtime/features/command_authorization/test_safety_authority.py::test_authority_and_stale_safety_inputs_fail_closed`

#### Setup

A runtime in `MOBILITY` with remote control enabled and one accepted remote
drive request.

#### Exercise

Advance the clock past the safety-input freshness bound and submit the next
remote request.

#### Verify

The second request returns `STALE_OBSERVATION`, the adapter received exactly one
actuator command, drive is inactive, and the workflow is `PAUSED`.

### The stale actuator command never reaches the adapter

`tests/general/runtime/features/command_authorization/test_runtime_command_lifecycle.py::test_stale_drive_command_is_rejected_with_a_stable_reason_code`

#### Setup

A booted runtime in `MOBILITY` with a fresh safety input, and a clock that
advances by a known simulated amount.

#### Exercise

Advance the clock past the freshness bound and submit a `DriveVelocityCommand`
issued at the earlier time.

#### Verify

The result is `STALE_COMMAND`, the adapter received nothing, and the last event
is `runtime.command_rejected` with that reason.

### A replayed sequence is refused

Planned, beside the existing authority tests in
`tests/general/runtime/features/command_authorization/test_safety_authority.py`.

#### Setup

A booted runtime in `MOBILITY` with a fresh safety input and one accepted
`DriveVelocityCommand`.

#### Exercise

Submit a second actuator command that reuses the accepted sequence id.

#### Verify

`SEQUENCE_OUT_OF_ORDER` comes back, the adapter holds exactly one actuator
command, and the last accepted sequence is unchanged.

### Local control takes the source and a handover stops motion

`tests/general/runtime/features/command_authorization/test_safety_authority.py::test_local_override_and_remote_lockout_define_control_source_precedence`

`tests/general/runtime/features/command_authorization/test_safety_authority.py::test_control_source_handoff_stops_existing_motion`

#### Setup

A runtime with remote control enabled and selected, and persistent drive
installed.

#### Exercise

Issue a local actuator command, select remote again, then disable remote and
submit another remote request.

#### Verify

The local request stops the remote motion and leaves the local source active,
the source handover stops motion before the new source can act, and the request
after the lockout returns `UNAUTHORIZED_ACTOR`.

## Integration

### The accepted lifecycle reaches the persisted event stream

`tests/general/runtime/features/command_authorization/test_runtime_command_lifecycle.py::test_cli_demo_writes_structured_event_log`

#### Setup

A temporary log directory and a run of the command-line demonstration with the
fixed seed.

#### Exercise

Read the event stream and the application log back from disk.

#### Verify

`runtime-events.jsonl` holds eight ordered parseable events, the first carries
the seed and the last is `runtime.command_result`. `application.jsonl` holds the
same events and ends with `telemetry.event_log_written` naming the count and the
path.

#### Teardown

The temporary directory is removed by the test fixture.
