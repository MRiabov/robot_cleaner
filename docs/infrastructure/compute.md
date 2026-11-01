# Developer compute

Where work runs, and the split between what a laptop does and what CI does.
There is no runner pool, no dispatch program, and no persistent remote studio.

## The three places work runs

| Place | Runs | Why |
| --- | --- | --- |
| the developer machine | the pre-commit gate, a focused test selection, a scene render when the change is about the scene | seconds to a few minutes of feedback |
| GitHub Actions, `ubuntu-latest` | the quality job and the complete test tiers | the merge authority, and the only place a complete tier runs |
| a machine sized for the job | a scene build, a long render, a policy run, or a model-backed evaluation | the work does not fit a laptop budget |

The third is a person's judgement, not infrastructure: run the job where its
measured time and memory fit, and report the machine with the measurement. There
is no wrapper to dispatch it and no transport for what a run produces; a run
writes under `artifacts/`, which Git ignores.

## The laptop budget

- `uv run --locked pre-commit run --all-files` before every commit.
- At most a hundred focused test node ids by hand, as
  `uv run --locked --extra render pytest -q <test-file-or-node>`.
- Do not run the complete general or environment-generation tier locally. Push
  the branch and let CI run it.
- A scene build or a render is a development run, not acceptance. Its output
  stays out of the canonical result.

## CI

[CI and CD](../general-architecture/ci-cd.md) owns the jobs, the plan, the
caches, and the budgets. Two facts shape local work:

- A Markdown-only change skips the test tiers; a change outside Markdown and
  Python runs the reached tiers complete.
- A change runs only the tiers whose sources it touches. The
  environment-generation tier is the scene and the modules its tests import, so
  a MuJoCo-only or script-only change does not pay for a complete scene build.
- The general tier uses affected-test selection against the newest `main`
  baseline, so a cold cache means the complete tier.

## Local configuration and secrets

- `.env` and `.env.r2` are local, ignored, and never committed. The asset store
  is the only thing that needs a credential, and
  [assets](assets.md#credentials-and-configuration) owns that file.
- A configuration value that a run needs to be reproduced is read from a tracked
  file or recorded with the run; it is never inferred from the ambient shell.
- A development render profile is chosen explicitly by the invocation that runs
  it, never inferred from a shell variable.

## What this document does not own

The invocations themselves:
[docs and code quality checks](../general-architecture/verification/docs-and-code-quality-checks.md).
The tier rules and budgets: [testing](../general-architecture/testing.md). The
asset store:
[assets](assets.md).
