# Runtime loop experiments

The question these measurements answer: what does the runtime loop cost per
simulated second, and which rate can be reduced without changing what the
runtime sees?

The mechanism rate is fixed: physics and controller preparation run on every
step, which is 100 Hz in this scene. The simulator-only elastic-mast diagnostic
is the only read that is sampled slower, following the run's execution profile
([simulation timing](../../simulation/simulation-loop/timing.md)). The
measurement below is what justifies that split, and the decision behind it is
[control loop ADR 01](../features/control-loop/ADR.md#01-one-fixed-mechanism-rate-and-a-declared-rate-for-simulator-only-diagnostics).

**The measurement.** One fresh-process run per configuration, on one Latitude
5410 developer laptop (`i5-10210U`), seed `811`, `dublin-street-close`, a
3-degree frontage grade, visualizer updates disabled, 30 warm-up steps, and 100
measured 0.01-second steps. The scene, seed, viewer mode, warm-up, and step
count are identical across the three rows.

| Loop | Diagnostic samples | Simulated s per wall s | Step p50 | Step p95 | Runtime share | Safety share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bare step | 0 | 0.837 | 11.87 ms | 14.08 ms | 0.0% | 0.0% |
| Full runtime, `production` | 100 | 0.690 | 13.81 ms | 19.08 ms | 4.3% | 3.4% |
| Full runtime, `development` | 10 | 0.856 | 11.47 ms | 13.17 ms | 1.8% | 0.4% |

At 100 Hz the mechanism-state transfer cost 48.15 ms across the measured
simulated second, and the reconciliation cost 1.30 ms. At 10 Hz the same two
stages cost 4.00 ms and 0.13 ms. The transfer, not the reconciliation, is the
safety expense on that backend, which is why the profile changes the sampling
rate of the diagnostic rather than the physics or the checks.

**What the numbers do not say.**

- These are single-run diagnostics with substantial fresh-process scene-build
  noise. The two timings establish the safety cost directly; the whole-run
  ratios do not yet support a stable performance comparison.
- The bare step loop did not reach real time on that laptop, so removing the
  runtime cannot by itself make the scene real time.
- The production run also spent more time inside the backend's step than either
  other run, so the difference between the whole-run ratios must not be
  attributed to Python alone.

**How to repeat it.** A repeat keeps the seed, the scene profile, the frontage
grade, the viewer mode, the warm-up, and the measured step count, and reports
each part of the loop separately so that scene build cannot hide a step-loop
change. Before the whole-run ratios are treated as a comparison, the runs are
interleaved and repeated in one session.

```bash
PYOPENGL_PLATFORM=glx uv run --locked --extra sim --extra render \
  python -m scripts.robot.benchmark_final_scene --visualizer-updates disabled \
  --seed 811 --profile dublin-street-close --frontage-grade-deg 3 \
  --warmup-steps 30 --steps 100 \
  --output-dir artifacts/performance/runtime-cadence-production \
  --execution-profile production --loop-mode full-runtime
PYOPENGL_PLATFORM=glx uv run --locked --extra sim --extra render \
  python -m scripts.robot.benchmark_final_scene --visualizer-updates disabled \
  --seed 811 --profile dublin-street-close --frontage-grade-deg 3 \
  --warmup-steps 30 --steps 100 \
  --output-dir artifacts/performance/runtime-cadence-development \
  --execution-profile development --loop-mode full-runtime
```

## Read next

- [Control loop](../features/control-loop/architecture.md): the two rates and
  the freshness bounds.
- [Runtime architecture](../architecture.md): where the loop sits in the
  actuator command lifecycle.
- [Development context](../../development-context.md): what is measured and
  what was measured on.
