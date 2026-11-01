# Evaluation code critique

Status (2026-10-31): open. Read-only. Code at `a16402e0`; nothing under `src/`
or `scripts/` was changed.

Scope: the policy qualification corpus, the qualification scripts, the record
readers, and the way the thesis measurement is produced. The scene and backend
are in [scene](code-scene.md) and [simulation](code-simulation.md); the policy
and runtime are in [policy and runtime](code-policy-runtime.md).

The short answer: the record shapes and readers are simulator-neutral, but the
only production producer of a qualification scene is the Genesis loader and the
qualified corpus is pinned to a Genesis backend revision. The migration plan
calls the qualification suite out of scope while the Genesis deletion gate
depends on the corpus path being runnable. That is a scope contradiction the
thesis cannot afford to discover at `MJ-5`.

## EVALC-1 · The qualification corpus is Genesis-only and pinned to a Genesis backend

**Severity:** high.

**Where:**
`src/robot_cleaner/simulation/genesis/environment/qualification_corpus.py:63`
(`_BACKEND_REVISION = "genesis-1.2.2-cpu"`), `:167` writes the registration with
that revision, `:179` calls `load_registered_residential_bundle`, `:184` maps a
failure to `M8StageFailure(GENESIS_BUILD)`;
`scripts/qualification/execute_final_scene_corpus.py:24` imports the corpus;
`scripts/qualification/render_final_scene.py:10` imports a Genesis review
module.

**What the code does.** The corpus runner materializes a scene, writes the
registration with the Genesis backend revision, loads it through the Genesis
loader, binds the Genesis runtime, and records the build, reset, and step
evidence. The qualification scripts call it. The scene writer itself is neutral
(`write_development_residential_source`), but the loader and the revision are
not.

**Why it matters.** The thesis measurement is a policy qualification rate. If
Genesis is deleted at `MJ-5`, the corpus runner and the scripts that produce the
rate stop working. The migration plan says "the policy qualification suite" is
out of scope; the code says the suite is on the Genesis deletion path. Freezing
the thesis on Genesis is legitimate, but then the code must keep that path
runnable until the thesis runs are done, and `MJ-5` must wait.

**Recommendation.** Make the corpus target a backend through the same factory
and loader seam as any other run, with `backend_revision` supplied by the
backend under test. Regenerate the registration with the MuJoCo revision. If
the thesis must stay on Genesis, keep the Genesis runner as a frozen archive and
state that `MJ-5` waits for the thesis; do not delete the only producer of the
measurement.

## EVALC-2 · The plan excludes the suite its deletion gate needs

**Severity:** high.

**Where:** [the migration plan](../../mujoco-migration.plan.md) "Scope" (policy
qualification suite out of scope) and "MJ-5" (delete Genesis after the gates);
`docs/simulation/backend-mujoco.md` "What Genesis still is" (Genesis is deleted
once the scene loading stage, the policy observation binding, and the reruns
pass); `docs/simulation/todo.md` "Motion-backed reruns" and "Genesis removal".

**What the plan says.** The plan says the qualification suite is out of scope,
and `MJ-5` deletes Genesis after the mechanism, reruns, loading, observation
binding, and CI tier pass. The corpus runner is not in that list, but it is the
only production path that turns a registered scene into the qualification
evidence.

**Why it matters.** `MJ-5`'s acceptance says
`rg -i genesis src scripts tests pyproject.toml uv.lock` returns nothing. The
corpus and the qualification scripts are in that search. Either the migration
adds a corpus re-point PR, or `MJ-5` cannot close, or the corpus is deleted and
the thesis loses its measurement path. The plan's scope and its gate contradict
each other.

**Recommendation.** Resolve the contradiction explicitly: add a corpus PR under
`MJ-3a`/`MJ-3b`, or record a frozen Genesis archive and a thesis-schedule gate
for `MJ-5`. Do not leave the qualification suite in "out of scope" while its
code is on the deletion path.

## What survives

The record models and readers are mostly neutral: the job record, episode trace,
policy qualification accounting, and the source-identity readers do not import
Genesis. The migration can keep them. The problem is the producer, not the
schema. The observation binding needs the identity fields in `SIMC-4`; once the
session exposes them, the readers can consume the MuJoCo records unchanged.

## What this means for the plan

- `MJ-3a` should include the corpus runner, or a separate PR should.
- `MJ-5` needs a thesis-schedule gate, not only a code gate.
- The plan's "out of scope" list should say "the qualification suite is not
  redesigned; its runner is re-pointed" rather than "out of scope".
