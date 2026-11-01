# Scene

One generated residential setting: one job site plus the surroundings a camera
or a route can see, with its content, job specification, and semantic ids (see
[scene](../../glossary.md#scene)). This nested epic under
[simulation](../README.md) owns how such a setting is described, generated,
joined, checked, exported, validated, loaded, and reviewed. It owns the content
families a scene is built from. It owns nothing about what the robot decides to
do once it is there.

The assembled scene is one [scene manifest](../../glossary.md#scene-manifest)
plus four [scene artifacts](../../glossary.md#scene-artifacts), and the content
they describe:

- one terrain height map, with the road, footpath, verge, kerb, property owner's
  lot, drives, paths, lawns and beds as regions of it;
- the house, its extensions, and its neighbours' visible shells;
- openings and glazing, with an exact pane surface for every cleanable pane;
- the front garden and the backyard, with their access, steps, structures, and
  water exclusions;
- vegetation and imported assets, each with one interaction role;
- the interior rooms a cleaning-head camera sees through the glass;
- the joins where built things meet, and the task interaction region that
  decides which of them may collide;
- a generated OpenUSD stage and its sidecar, which a renderer or a review run
  loads instead of rebuilding the scene.

## Closes when

A frozen set of scene manifests is generated, validated, exported, validated,
loaded, and rendered, and every content feature's review of created geometry
passes on that same revision.

The check is the policy qualification evaluator over the frozen corpus reports.
Its entry point is the policy qualification runner, which takes the policy
qualification suite and is not built until the MuJoCo executor exists
([policy qualification testing](../../evaluation/features/policy-qualification/testing.md)):

```bash
uv run --locked --extra sim --extra render python \
  scripts/evaluation/run_policy_qualification.py \
  --suite "$POLICY_QUALIFICATION_SUITE" \
  --output-dir "$RUN_OUTPUT"
```

The policy qualification suite file and the run output are named per run, and
the policy qualification suite is frozen before any result is seen.

The requirements it proves are
`ENV-010` for the review, `ENV-013` for the ground, and `ENV-012` for breadth.
A manifest that is missing, stale, or invalid stays in the result as a failure;
the epic does not close on a corrected subset.

The check runs four check groups, and it passes only when every check in every
group passes:

| Check group | What it proves |
| --- | --- |
| Neutral property | the `1,000` preregistered manifests are distinct, meet every mandatory job condition minimum, and their digests are current |
| Reference closure | the categorical, pair, bin, terrain, and soiling condition set is closed and reproduces; at least `100` units are selected by a fixed rule and each is reviewed against its exact render |
| Backend policy qualification | every unit builds, resets, steps, renders, and meets its budget, in the neutral order and bound to the same scene digest |
| Business job | every scene carries complete evaluator truth, the manifest reservation is fixed and qualified, and the `1,000` scenes are disjoint from every other split |

The review selection follows a fixed rule: two units per condition bucket, the
named fixed profiles, the metric extrema, and the detected outliers, filled to
at least `100`. Selection writes no verdict; a fresh reader reviews each
selected unit, and a failed unit stays in the result rather than being replaced.
The run peaks at `8,790,368 KiB`, so the policy qualification runner is sized
for `10 GiB`, which is separate from the ordinary CI budget.

## Read next

- [Architecture](architecture.md): the generator, the composition rules, the
  manifest, the three scene artifacts, loading and its validation, and the
  review rule.
- [Features](features/README.md): the ten content families, their requirements,
  data models, decisions, checks, and files.
- [Reference](reference/README.md): the Dublin and Tralee typology research the
  content answers to; background, never a requirement.
- [Manual verification](manual-verification.md): the case the owner runs on one
  randomly generated scene, and the viewer entry point that sets it.
- [Decisions](ADR.md): the choices this nested epic owns.
