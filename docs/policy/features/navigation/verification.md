# Navigation verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case |
| --- |
| Two reachable windows are visited and the job ends inside |
| A route into a no-go region is refused |
| Low confidence and stale input refuse a route |
| A route inside the stop buffer is refused |
| A frame mismatch transforms nothing |
| A fault or lost connection stops in place |

## Evidence

- Entry point: `scripts/verification/policy/features/navigation/`
- Artifact: `artifacts/verification/policy/features/navigation/<name>/`
- Verdict: kept with the artifact, accepted or a correction that names the case.

No entry point exists yet. The first one lands with the case that needs it;
until then this list is run by hand, without a recording.
