# Agent Task: Profile And Reduce Genesis Development-Loop Diagnostics

Status: Implemented; validation in progress
Owner: Software and simulation
Branch: `perf/m9-dev-safety-cadence-profiling`
Base: `origin/feature/m9-residential-manual-control`

## Outcome

Genesis development workflows retain 100 Hz physics and controller preparation
while sampling the simulator-only elastic-mast diagnostic at 10 Hz. Explicit
production and qualification workflows retain every-tick sampling. The
integrated benchmark reports each non-Genesis step stage separately so physics
cost cannot hide controller, scheduling, state-transfer, safety, or observation
overhead.

## Scope And Profiles

- `development` is the default Genesis execution profile and samples exact
  elastic state on 10 of every 100 simulation ticks.
- `production` is explicit and samples exact elastic state on every simulation
  tick. Accepted runtime loaders, qualification scenarios, and elastic evidence
  select this profile directly.
- Reset settlement retains full-rate sampling in both profiles.
- Physics, solver substeps, controller target preparation, viewer cadence,
  collision roles, fault thresholds, and command authorization do not change.
- The 10 Hz development interval bounds detection of a new elastic diagnostic
  condition to at most 0.1 simulated seconds. Fault confirmation remains based
  on simulated duration rather than number of samples.

## Measurement Contract

The fresh-process integrated-scene benchmark records count, total, mean,
median, p95, and measured-wall-time fraction for:

- mechanism target preparation;
- viewer cadence selection;
- Genesis stepping, separated by whether visual state is published;
- simulation clock and sequence bookkeeping;
- safety cadence selection;
- mechanism-state device/host transfer;
- elastic safety reconciliation; and
- the final broad observation outside the measured step interval.

It additionally reports aggregate Genesis-step duration, aggregate non-Genesis
duration, aggregate safety overhead, and unattributed profiler overhead. These
are developer diagnostics, not qualification evidence.

## Acceptance Scenarios

### Development cadence

- Given the default development profile at a 0.01-second timestep,
- when 100 physics ticks execute,
- then physics and controller preparation execute 100 times while exact elastic
  state is transferred and reconciled exactly 10 times.

### Production cadence

- Given an explicit production profile at a 0.01-second timestep,
- when 100 physics ticks execute,
- then exact elastic state is transferred and reconciled 100 times.

### Diagnostic accounting

- Given a measured benchmark interval,
- when the integrated scene advances,
- then every step-loop stage above has explicit samples and aggregate overhead,
  and the profiler is disabled outside that interval.

## Verification

```bash
just development-dispatch 'just check'
just development-dispatch 'uv run --locked pytest -q tests/genesis/runtime/test_safety_schedule.py tests/genesis/runtime/test_genesis_observation_reads.py tests/genesis/environment/test_final_runtime_control.py tests/genesis/robot/test_runtime_elastic_mast.py tests/genesis/environment/test_residential_load_contract.py'
```

Fresh-process development/production A/B measurements use the same seed, scene,
viewer mode, warm-up, and measured step count.

### Local diagnostic result

The following fresh-process runs used seed `811`, the `dublin-street-close`
profile, a 3-degree frontage grade, disabled visualizer updates, 30 warm-up
steps, and 100 measured 0.01-second steps on the same laptop.

| Loop | Safety samples | Sim/wall | Step p50 | Step p95 | Measured non-Genesis | Measured safety |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bare `Scene.step()` | 0 | 0.837x | 11.87 ms | 14.08 ms | 0.0% | 0.0% |
| Full runtime, production | 100 | 0.690x | 13.81 ms | 19.08 ms | 4.3% | 3.4% |
| Full runtime, development | 10 | 0.856x | 11.47 ms | 13.17 ms | 1.8% | 0.4% |

At 100 Hz, safety state transfer cost 48.15 ms across the measured second
(0.481 ms mean per tick), while reconciliation cost 1.30 ms total (0.013 ms
mean per tick). At 10 Hz, those totals fell to 4.00 ms and 0.13 ms. The dominant
safety expense is therefore the Genesis mechanism-state device/host transfer,
not the Python reconciliation logic.

The bare loop itself did not reach real time on this CPU, so removing Python
cannot by itself make this scene real-time. The production run also spent more
time inside `Scene.step()` than either the bare or development run;
consequently, the difference between whole-run ratios must not be attributed
entirely to Python. These are single-run diagnostics with substantial
fresh-process scene build noise. The stage timings establish the safety cost
directly, while a repeated interleaved benchmark is required before treating the
whole-loop ratios as a stable performance comparison.
