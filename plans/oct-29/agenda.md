# Agenda

One table, in execution order. This is not the canonical route — that is
[the development plan](../../docs/development-plan.md#the-route), and the PR
plans are [docs cutover](docs-cutover.plan.md),
[part restructure](part-restructure.plan.md), and
[developer loop](developer-loop.plan.md). This file orders the work that is
actually next against the code that exists today.

Status (2026-10-31): docs cutover PR 1–4 are merged and PR 5 is not written;
the developer loop's PR 1 and PR 3 are partly in the tree and PR 2 is
superseded; the part restructure has not started; MuJoCo, the articulated
robot, the accepted scene corpus, the dataset, and the policy do not exist.

| # | Work | Delivers | Size | Blocked by |
| --- | --- | --- | --- | --- |
| 1 | Docs cutover PR 5 | the structure and link tests, the three banned-pattern tests, and an `AGENTS.md` that links instead of restating the documents it names | S, one PR | — |
| 2 | MuJoCo step 1 | locked dependency, backend package, import rule, one reset/step/read end to end | S–M, one PR | — |
| 3 | M3-R1, the articulated robot | chassis, four driven wheels, mast yaw and elevation and extension, outriggers, cleaning head with the compliant brush, four camera frames, each measured in motion | L, weeks | 2 |
| 4 | Cleaning and navigation, first motion-backed run | the pane sweep and the site route are partly coded, but no motion-backed test has ever passed; the closed M5 and M7 work is reference, not a result | L, and it has already failed once | 3 |
| 5 | MuJoCo step 4 | loading and observation binding: one generated scene produces measured observations end to end | M | 3 |
| 6 | M8 scene corpus | the content families accepted on one integrated scene, each with its review of created geometry | L, open ended | 4, 5 |
| 7 | M9 handoff | scene to policy observation, episode trace, and job record; the first real episode | M | 4, 5, 6 |
| 8 | Dataset build and audit | generate the corpus, run the per-consumer audit, repair the earliest owner | L, iterative | 7 |
| 9 | Probes and baseline | real-model probes, the deterministic baseline, the paired comparison | M | 8 |
| 10 | Policy implementation | slow target decision, fast execution, deterministic envelope and sweep; route step 20 | L | 9 |
| 11 | Reliability loop and seal | route steps 21 and 22 | L | 10 |

## Off the critical path

| Work | Why it is not in the table |
| --- | --- |
| Part restructure PR 6–13 | A behaviour-preserving move of 266 files. It unblocks no product outcome, and the files it moves are the files rows 2–4 change first. Do it when the tree is quiet. |
| Developer loop PR 2 | "Scripts instead of a task runner" is stale: the repository uses `just` and pre-commit, and `AGENTS.md` names `just check`. Treat as superseded. |
| The rest of developer loop PR 1 and PR 3 | The Genesis recipes, the `sim` extra, and the dead `.github/actionlint.yaml` runner label go with MuJoCo step 6, not before: Genesis is still the runnable reference. |

## What the proposed order gets wrong

- **"Then debug the dataset."** There is no dataset to debug. A dataset is
  episodes, an episode is a job in a scene running on a robot, and rows 3, 5,
  and 6 produce those. Debugging data before that is debugging a generator that
  no episode has run.
- **"Then implement the policy."** Rows 8 and 9 are separated by the probes for
  a reason: the probes decide whether the two-model composition can carry a
  tier before the policy is built, which is the cheapest point to find out.
- **"All owner questions are closed."** Most are. What remains does not block
  rows 1–4: the tank, mass, and slope budgets (`HW-5`–`HW-7`) and the mast
  architecture feed the stability and reach gates at rows 4–5; about ten scene
  content questions are the generator iteration of row 5; the four policy
  questions and the learned-cleaning-model question wait for row 7. Access width
  is the only one that blocks a scene gate directly.

## Next three actions

1. Docs cutover PR 5.
2. MuJoCo step 1.
3. M3-R1, beginning with the wheel and mast joints that make a measured metre
   possible.
