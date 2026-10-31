# Command authorization verification

The cases a person runs to accept this feature. The software tests are in
[testing](testing.md) and run in CI; a case here is accepted only when it
has been seen and either accepted or corrected.

## Cases

One row per scenario in [the acceptance criteria](requirements.md#acceptance),
run by hand. The case names the outcome it expects, and the scenario is the
detail.

| Case |
| --- |
| A fresh physical mode lets drive reach the adapter |
| Given a stale actuator command, when it arrives, then nothing reaches the adapter |
| Given one outrigger under load, a mast actuator command is refused |
| Given deployed outriggers, a drive actuator command is refused |
| Given a replayed sequence, when it arrives, then it is refused |
| A remote actor without the source is refused |
| Given an active emergency stop, any actuator command is refused |

## Evidence

- Entry point: `scripts/verification/runtime/features/command-authorization/`
- Artifact: the same path under `artifacts/verification/`, named for the script
- Verdict: kept with the artifact, accepted or a correction that names the case.

No entry point exists yet. The first one lands with the case that needs it;
until then this list is run by hand, without a recording.
