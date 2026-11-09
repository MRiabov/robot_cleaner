# Project pause handoff

Status (2026-11-09): the repository is paused, not abandoned. This file is a
`plans/` record: it is ephemeral, and it is not the specification. No merge is
implied. The owner starts a job on 2026-11-15 and cannot carry the project at
the current intensity after that date.

This file is the state a later session starts from. It records what exists, what
is missing, the owner's review note in their own words, and the decision the
next session has to make before writing code.

## Why the pause

The owner is an MSc in AI student and must use AI in the thesis. The intended
deliverable was the EASY tier (P0: at least `30 %` of EASY jobs complete) with a
model-backed policy, and the driving policy was intended to be a VLA.

The owner's pause note, verbatim:

> I'm a MSc in AI student, so I must use AI here. likely the Easy status
> completely.

> it's not a deadline, but effectively it is. I have a job starting nov 15th so
> after it I can't be so involved.

On 2026-11-09 the assessment was:

- P0 with the real executor plus a VLA is a `6` to `10` week build, not a `5`
  to `10` day one.
- The owner has six working days before the job starts.
- The preliminary paper can close in that window. The evaluation cannot.
- A paper plus one model-backed pilot (target selection or high-level
  navigation, with an oracle executor) is the only AI-bearing deliverable that
  fits. It is not P0, and it must be labelled as a pilot.

Effort to date since the restart on 2026-10-29: `11` active days out of `12`
calendar days, with six high-intensity days (29 October to 3 November) and five
light days. Before the break, the July run had `18` active days (29 June, 10 to
23 July, 25 to 27 July). Commit counts are not hours; they are a rough record of
activity.

## Where the work stands

The runtime, the safety layer, the reference planner, and the scene generator
exist. The model-backed policy is not started. The robot's simulated motion is
the open blocker.

| Part | Status |
| --- | --- |
| Runtime and actuator command path | Built: workflow state and physical mode are separate, an actuator command is checked for operator, workflow state, physical mode, freshness, and sequence, and a refusal carries a reason code |
| Safety and stability | Built: drive and mast exclusion, outrigger and support-load preconditions, freshness bounds, parameterised stability |
| Reference policy | Built as a fixed-rule planner: window order, cleaning path, and navigation; no motion-backed acceptance has passed |
| Scene generation | Built: residential scene specification, terrain height map, OpenUSD export, imported-asset preparation, review harness |
| Evaluation | Built as contracts: job record, episode trace, the three record readers, policy qualification and challenge sets, counted job attempts |
| Articulated robot | **Built, not accepted.** Four collidable wheels, rear drive, passive front casters, mast, outriggers, brush, cameras. Wheel-motion test passes; articulation, brush, and passive-bending cases are not accepted |
| MuJoCo backend | **Built, not accepted.** Builds the URDF and a generated scene, resets settled, steps, observes, drives from the keyboard, and executes a whole-window plan. Mechanism, cleaning, and navigation cases are not accepted |
| Brush-pose channel | **Built, not accepted.** The camera measures position and shape; the head inertial unit supplies orientation. The marker bench is P2 |
| Scene content | **Not accepted.** No batch of 3D scene objects has passed its review |
| Policy-ready data handoff | **In progress, nothing accepted.** Contracts exist behind the runtime contract |
| Prediction-origin contracts | **Not started** |
| Model-backed policy | **Not started.** No weight, dataset, or capability has been measured |

The one rule: until the articulated robot moves through contact on the MuJoCo
backend, no policy result counts as robot execution.

The mechanism failures that block a cleaning result:

- `p0-scene-physics-v1` copied MuJoCo's default contact softness into every
  material and flipped the sign of `solref`; the fix is specified but not
  implemented, so no contact result from this backend is a mechanism result.
- The brush press does not seat on most waypoints; the head rests on the lintel
  instead of the pane.
- The head still touches the lintel and the west reveal at a `30 mm` plan
  clearance.
- The pane coverage bands sweep upward because a loaded downward pass asks the
  extension axis to retract, which it cannot do.
- The outrigger support load is a declared oracle truth, not a measured load.
- The caster yaw transient is measured but not in the runtime state snapshot.
- `plan_working_position` takes about `0.35 s` per call, and the search grid and
  mast pose solver are not decided in a document.

No owner acceptance has ever happened. A green test, a recording, a plan, and a
report are not acceptance. The only acceptance verdict is an owner verdict kept
with the output, and none exists.

## What is missing: the owner's review note, verbatim

The following is the review note the owner supplied on 2026-11-09. It is
reproduced without edits so the next session starts from the owner's words, not
a summary.

```text
**The class:** a document says the policy consumes a *contract* (estimated map, cleaning map, belief state, workability result), but no typed model or producer exists yet. The harness then fills the gap from `ResidentialSceneSpec` or a scenario constant, and the code looks correct while consuming oracle truth. Anything below is that same leak in a different feature.

## The list

1. **The estimated map has no typed contract at all.**
Docs: [perception §The estimated map and localization](docs/policy/perception.md), [policy architecture §Internal representation and belief state](docs/policy/architecture.md), and [development context](docs/development-context.md) (“Estimated map and localization: Not built at runtime”; “Prediction-origin contracts: Not started”).
Code: there is no `EstimatedMap`, no `BeliefState`, and no map producer. The only 3-D map-like object is `MastGuardrailKeepOutVolumeSet`, built from the scene.
It bites: already. Every item below is downstream of this one.

2. **There are four partial “maps” and no single one.**
`SiteGeometry` (2-D stay/no-go/terminal pose) in [navigation data-models](docs/policy/features/navigation/data-models.md); `MastGuardrailKeepOutVolumeSet` (3-D boxes/classes/clearances) in [mast-guardrail data-models](docs/runtime/features/mast-guardrail/data-models.md); the cleaning map (window faces + named regions + regional depth) in [policy architecture §The cleaning map](docs/policy/architecture.md); and terrain/support/obstacles as prose in [perception](docs/policy/perception.md) and the [navigation README](docs/policy/features/navigation/README.md).
Each is built independently from the scene or a scenario constant. After reconstruction you will have four adapters, not one.

3. **Map provenance is missing where it matters.**
[perception §The rule every estimator follows](docs/policy/perception.md) requires every output to carry prediction origin, frame, capture time, uncertainty, source revisions, and expiry. `MastGuardrailKeepOutVolumeSet` carries only `source` and `observed_at_s`; `SiteGeometry` has revision/confidence/time but no origin or expiry; `WindowFaceWorkability` expects a `map_revision` that no map emits.
It bites: the moment you try to implement `DEFERRED`, stale-map refusal, or `KEEP_OUT_UNKNOWN` honestly.

4. **The keep-out adapter leak is the visible symptom, including its classification rule.**
`keep_out_for` / `scene_keep_out` in [keep_out.py](src/robot_cleaner/policy/features/mast_path_planning/keep_out.py) consumes `ResidentialSceneSpec`. Worse for reconstruction: `_classify` infers volume class from semantic-id string conventions (`endswith(".lintel")`, `".reveal." in id`, `startswith(f"{window_id}.")`), and `_highest_window_top` reads `scene.job_specification.target_pane_ids`.
A reconstructed map will not reproduce those names. The map contract has to carry the class per object, not have the adapter parse generated ids.

5. **`build_window_target(scene, window_id)` is the older, larger version of the same leak.**
It reads `scene.pane_surfaces`, `scene.objects` geometry, and `scene.approach_poses` in [cleaning.py](src/robot_cleaner/policy/features/cleaning/window/cleaning.py). The docs are split on this: [cleaning file-trees](docs/policy/features/cleaning/file-trees.md) says it “derives … from the scene”, while [policy architecture §The cleaning map](docs/policy/architecture.md) says planning never reads raw scene geometry and [cleaning README](docs/policy/features/cleaning/README.md) says the executor consumes `WindowFaceWorkability` and a `PaneTargetProvider`.
So this is both a code leak and a doc-internal contradiction.

6. **The window-face contract does not exist, but three features already claim to consume it.**
[cleaning data-models](docs/policy/features/cleaning/data-models.md) says each window face is a `WindowTargetSet`; [window-order ADR 04](docs/policy/features/window-order/ADR.md) says `WindowTargetSet` is per window face with `window_face_id`; [window-order data-models](docs/policy/features/window-order/data-models.md) puts `window_face_id`, `window_pane_cleanability`, and `required` on `JobPane`.
Code has per-window `build_window_target(scene, window_id)` and a `JobPane` with none of those fields. The policy todo already lists “Add `JobPane.window_face_id`”. This will surface at step 8/9, before the P0 job counting can be correct.

7. **`assess_window_face_workability` / `WindowFaceWorkability` is specified but absent.**
Docs: [policy architecture §The workable window face decision](docs/policy/architecture.md), [policy ADR 04](docs/policy/ADR.md), [policy todo](docs/policy/todo.md). Cleaning claims it consumes the result; window order claims it records `SKIP`/`DEFERRED`; navigation data-models reference it.
Code: no predicate, no result type. `plan_working_position` is quietly doing a fragment of it.

8. **`plan_working_position` returns the wrong shape for the contract above.**
Docs require `WorkingPositionSearch` with `positions`, `rejection`, `map_revision`, and `mechanism_revision`; `WorkingPosition` itself carries `worst_edge_margin_g`, `limiting_support_edge`, and `stance_slope_rad` ([navigation data-models](docs/policy/features/navigation/data-models.md)).
Code returns one `WorkingPosition | None`, has none of those fields, and its docstring explicitly assumes level ground. So the stance/support part of the workability predicate has no input contract yet.

9. **The job definition is missing fields the docs already use for counting.**
`JobPane` lacks `window_face_id`, `window_pane_cleanability`, and `required` ([window-order data-models](docs/policy/features/window-order/data-models.md)). Those are not cosmetic: they drive `SKIP` vs manual/out-of-scope accounting and job completion.

10. **Empty/unknown keep-out is not representable.**
`MP-010` and `MG-019` say an empty set is `KEEP_OUT_UNKNOWN`, never free space. But `MastPathDecision` has no field for it, and `MastGuardrailKeepOutSource` has only `SCENE`/`ESTIMATED_MAP`. The model comment says “the caller reports `KEEP_OUT_UNKNOWN`”, but there is no caller or result field that can.
Also `MG-014`’s lifecycle—precompute at work-area install, rebuild on target-window change—is not implemented; `scene_keep_out` is called ad hoc and the executor’s `keep_out` is optional.

11. **`MastPathRequest.target_inside_volume_ids` is a dead contract field.**
[mast-path-planning data-models](docs/policy/features/mast-path-planning/data-models.md) says it is a caller input because only the caller knows whether the target is a cleaning contact or a free pose. The field exists with default `()`, the planner never reads it, and the executor never sets it.
Either the goal check is wrong for a target that puts a body inside a volume, or the field should not exist. You will discover which when a target legitimately sits inside the target pane’s clearance.

12. **The off-simulator map producer is an explicit todo, not a contract.**
[mast-guardrail todo](docs/runtime/features/mast-guardrail/todo.md) (“The off-simulator scene object map”) says the source, freshness, and `UNKNOWN` behaviour are undecided, blocking `AUT-010` off the simulator. `ESTIMATED_MAP` exists in the enum but has no producer. This is the same leak, already acknowledged in a ledger.

13. **Protected objects and stay/no-go have no shared model.**
The workability predicate and [navigation README](docs/policy/features/navigation/README.md) read protected objects, obstacles, and stay/no-go from the estimate. `SiteGeometry` has stay/no-go but no protected objects; the keep-out set has classes but no protected semantics; nothing joins them. Today a protected object can only appear as a generic `SCENE_OBJECT` box, with no “stop or reroute” input.

14. **Navigation’s geometry is hardcoded scenario truth, not the job specification.**
[site_navigation.py](src/robot_cleaner/policy/features/navigation/site_navigation.py) builds `_scenario_geometry` and `_approach_poses` as constants. Docs say the job specification supplies routes and cleaning bases, and `SiteGeometry` comes from an oracle-backed source only until the estimated map exists. This is the same boundary as item 5, one feature over; it will surface when the two-window scenario is replaced by a real job.

15. **Minor but symptomatic: the oracle-reference contract points at a file that does not exist.**
Docs name `policy/features/cleaning/oracle_reference.py` with `PaneTargetProvider`; the code file is `oracle_reference_policy.py`. The intended provider boundary is not the one implemented.

The common thread: **the repo has contracts for what the policy *does* (commands, proposals, records) but not for what the policy *sees* (map, geometry, workability).** The scene spec is standing in for all of them, and each scene consumer you add now is a future adapter you will have to rewrite.
```

The owner's addendum, verbatim:

> all the policy. Driving was meant to be done with a VLA too.

The review note is a dependency graph, not a backlog. `EstimatedMap` and
`BeliefState` are the root; the window-face contract, workability predicate,
and `JobPane` fields are the next layer; cleaning, window order, navigation, and
the EASY count are consumers. Adding a VLA on top of scene-oracle inputs would
add a second consumer of oracle truth, not a model-backed policy.

## The paper

`docs/paper/paper.md` is the working manuscript. It is a preliminary system
paper, not an end-to-end results paper; its own notes say so at lines 30 to 46.

The abstract currently claims that the work achieves robust motion planning and
builds a policy that navigates and cleans windows autonomously. The repository
says no end-to-end result, no owner acceptance, and no model-backed policy
exist. Align the abstract with the honest scope before submission.

The paper is mostly source notes in HTML comments. The prose exists for the
abstract and the introduction; the body, the figures, the tables, the reference
check, and the LaTeX build are still to do.

State of the paper files:

- The preliminary draft and the abstract/introduction are local commits on
  `main` (`9ffbbd0d`, `223e55d0`) that are not pushed to `origin/main`.
- The primary checkout also has uncommitted edits to `docs/paper/paper.md`
  (`54` insertions, `51` deletions) and an untracked `.zed/` directory.
- Do not discard either. Commit or push the paper before cleaning up the main
  worktree.

## The thesis decision

The thesis plan is `plans/oct-31/review/thesis/thesis-plan.md`.

| Shape | Contribution | Status |
| --- | --- | --- |
| A. Benchmark and protocol | Benchmark, qualification methodology, reference baseline, failure analysis | No model, so it does not satisfy "must use AI" |
| B. Benchmark, protocol, one model-backed responsibility | A plus target selection and a paired result against a fixed-rule and an oracle baseline | Recommended default; uses an oracle executor |
| C. Full composed policy | B plus model-backed execution and a P0/P1 rate | High risk; needs the robot and the model proven by the decision date |

The six working days fit two deliverables:

1. The preliminary paper: system design, evaluation protocol, component
   measurements, and negative results.
2. The paper plus one model-backed pilot: target selection on `5` to `10` EASY
   scenes with an oracle executor, or high-level navigation on a flat plane.
   The pilot is only worth attempting if the model path works in the first two
   days.

Neither deliverable is P0. P0 EASY with the real executor is `6` to `10` weeks;
adding a VLA driving policy is a second thesis. The full 15-item contract stack
is `4` to `8` weeks of docs-first work before the AI result.

## Branches and open pull requests

- `implement-proper-deterministic-cleaning`: the long-running integration
  branch in the worktree that was active on 2026-11-09; open PR #286.
- `feat/mast-path-approach`: open PR #304 (WIP, red).
- `plan/297-guardrail-entrypoint`: open PR #298.
- `main` is three commits ahead of `origin/main`: the paper draft, the
  abstract/introduction, and the naming guidance. Those commits are local only.
- Many older worktrees remain under `.worktrees/`. They were not cleaned up
  because the project paused rather than merged. Do not delete a worktree with
  uncommitted work without checking it first.

## What to do on resume

1. Read `docs/development-context.md`, this file, and the thesis plan.
2. Decide the deliverable: paper only, or paper plus one model-backed pilot. Do
   not start the 15-item contract stack.
3. If the pilot: write the scope decision (oracle executor, `5` to `10` EASY
   scenes, target selection or high-level navigation, the paired metric, the
   null-result plan) and get the supervisor's sign-off before code.
4. Preserve the paper: commit or push the local `main` commits and the
   uncommitted `docs/paper/paper.md` edits first.
5. If the real executor is required: treat it as a new project phase, starting
   with the contact-configuration fix and the brush press, and do not report a
   policy result until the robot moves through contact.

## What not to do

- Do not implement the 15 contracts as a batch; they are a dependency graph, not
  a backlog.
- Do not add a VLA on top of scene-oracle inputs; it would be a second consumer
  of oracle truth.
- Do not claim autonomous cleaning, EASY completion, or a VLA result from the
  current state.
- Do not rerun or tune a policy qualification suite; none has been frozen or
  run.

## Evidence

- `docs/development-context.md#where-the-work-stands`
- `docs/development-context.md#no-acceptance-has-happened`
- `docs/development-context.md#gaps-and-risks`
- `docs/evaluation/features/policy-qualification/todo.md`
- `docs/policy/features/cleaning/todo.md`
- `docs/paper/paper.md`
- `plans/oct-31/review/thesis/thesis-plan.md`
- `docs/development-plan.md#the-build-order`
