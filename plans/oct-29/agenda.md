# Agenda

One table, in execution order. This is not the canonical route — that is
[the development plan](../../docs/development-plan.md#the-build-order). The PR plans
are [docs cutover](docs-cutover.plan.md),
[code restructure](code-restructure.plan.md), and
[developer loop](developer-loop.plan.md).

Status (2026-10-31): docs cutover PR 1–4 are merged and PR 5 is not written; the
code restructure has not started; MuJoCo, the articulated robot, the P0 scene
slice, the dataset, and the policy do not exist.

| # | Work | Delivers | Size | Blocked by |
| --- | --- | --- | --- | --- |
| 1 | Docs cutover PR 5 | structure and link tests, the three banned-pattern tests, an `AGENTS.md` that links instead of restating | S, one PR | — |
| 2 | Code restructure PR 6–13 | the 266 modules move into the epic and feature tree, so one feature is one directory to read; PR 6 is the move map and moves nothing; PR 13 adds pyrefly last | M–L, eight PRs | 1 |
| 3 | MuJoCo step 1 | the locked dependency, the backend package, the import rule, one reset/step/read | S–M, one PR | 2 |
| 4 | The articulated robot | chassis, four driven wheels, mast yaw and elevation and extension, outriggers, cleaning head with the compliant brush, four camera frames, each measured in motion | L, weeks | 3 |
| 5 | Cleaning and navigation, first motion-backed run | the pane sweep and the site route are partly coded, but no motion-backed test has ever passed; the closed work it came from is reference, not a result | L, and it has already failed once | 4 |
| 6 | The P0 scene slice | the front elevation with three or four panes, the front ground including the terrain-region fix, and the approach. Not the rich corpus | M–L | 4 |
| 7 | The data handoff | scene to policy observation, episode trace, and job record; the first real episode | M | 5, 6 |
| 8 | Dataset build and audit | `EASY` jobs only; the audit repairs the earliest owner, which is usually the scene or the labels | L, iterative | 7 |
| 9 | Probes and baseline | real-model probes, the deterministic baseline, the paired comparison | M | 8 |
| 10 | The two policy roles | the target decision and the execution; the first P0 measurement at 30% of `EASY` | L | 9 |
| 11 | P1 content and levers | the rear elevation, the backyard, up to three complications, and the perception and estimation models; the 60% `STANDARD` gate | L | 10 |
| 12 | Reliability loop and sealed qualification | the 90% mixed P2 gate | L | 11 |

## Not in the table

| Work | Why |
| --- | --- |
| Developer loop PR 2 | "Scripts instead of a task runner" is stale: the repository uses `just` and pre-commit, and `AGENTS.md` names `just check`. Treat as superseded. |
| The rest of developer loop PR 1 and PR 3 | The Genesis recipes, the `sim` extra, and the dead `.github/actionlint.yaml` runner label wait for MuJoCo step 6, because Genesis is still the runnable reference. |

## What the proposed order gets wrong

- **The rich scene corpus is not a P0 item.** A P0 job is `EASY`: the front
  elevation, three or four panes, level or gently sloped ground. The backyard,
  the neighbours, the interior, the vegetation, the imported assets, and the
  complications are `STANDARD` and later, so they are row 11. Building them
  first is modelling with no job to run.
- **The terrain is broken, not assumed.** The benchmark ground floats the ground
  surfaces `0.05`–`0.15 m` above the collision plane and the robot jams at
  `0.76 m` with the wheels still down, so the terrain-region fix sits inside
  row 6 rather than being a precondition someone has already met.
- **"Then debug the dataset."** There is no dataset to debug. A dataset is
  episodes, an episode is a job in a scene running on a robot, and rows 4 to 7
  produce those.
- **"Then implement the policy."** Row 9 is there because the probes decide
  whether the two-model composition can carry a tier before the policy is built,
  which is the cheapest point to find out.
- **"All owner questions are closed."** Most are. What remains does not block
  rows 1–4: the tank, mass, and slope budgets (`HW-5`–`HW-7`) and the mast
  architecture feed the stability and reach gates at rows 4–6; about ten scene
  content questions are row 6 and row 11; the four policy questions wait for
  row 8. Access width is the only one that blocks a scene gate directly.

## Next three actions

1. Docs cutover PR 5.
2. Code restructure PR 6, the move map.
3. MuJoCo step 1.
