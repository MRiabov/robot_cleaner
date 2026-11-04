# Development principles

How the repository is built and how a change is reviewed. The documents named
here are the specification; a change that invents a name, data model, or pattern
not in them is wrong. Read `AGENTS.md` first; it is the entry point. This file
is the rule behind it.

## Why this file exists

The repository has 266 modules and about 74,000 lines, and the documents that
described them drifted: the implementation plan's layer list stopped
matching the packages, the trackers became the delivery history, and milestone
codes became names. The features were not unusually hard; the repository had
no rule that said which document decided and which check proved it.

This file is the rule. It is deliberately short on aspiration and long on things
a check or a reviewer can reject.

## The spec decides

- `docs/` is the specification. Code conforms to it, and generated output is a
  derived view, never a source of names.
- Every changeset starts in `docs/`. The owning feature's `requirements.md`,
  `data-models.md`, `testing.md`, `manual-verification.md`, and `file-trees.md`
  are written or corrected before the code, with `contract.md`, `storage.md`,
  and `behaviour.md` where the feature has them.
- If code needs a data model, stored data, path, or function the documents do
  not carry, the fix is a document change first.
- A bug fix that restores documented behaviour is still a document change when
  the document was wrong; fix the document in the same commit.
- A measurement may correct a document. Re-run the measurement, capture the
  invocation, and update the document; never edit the document to match a
  guess.

## One complete slice

- Review a change vertically: one slice from requirement through code and tests,
  not a layer of schemas, then a layer of routes, then a layer of screens.
- One feature per changeset. Do not combine an opportunistic refactor with
  feature work.
- A change is done when the behaviour is delivered, its tests pass, and the
  documents are updated. "Scaffolded", "compiles", and "schema-valid stub" are
  not done.
- Every epic has at least one end-to-end test. An end-to-end test uses real
  stored data and real code; only an external paid endpoint is mocked.
- A feature that fails its end-to-end test does not pass, regardless of unit
  tests.
- A stub validates serialization, process, timeout, and failure plumbing only.
  It does not satisfy perception, estimated map, reasoning, action, or autonomy
  work.
- Do not pre-create speculative modules. Add a module when its owning behaviour
  exists.

## How a change is delivered

1. Read `AGENTS.md`, the `pr-driven-workflow` skill, this file, the glossary,
   and the documents that own the change.
2. Write or correct the owning documents. Stop and ask if the change crosses a
   decision the architecture reserves.
3. Implement the smallest complete slice: one feature, its code, its tests.
4. Run the local check and the focused tests. Add the failure case.
5. Capture the validation in the pull request; commit the documents and the code
   together.
6. Merge only after canonical CI is green.

## Verification is a predicate

- A verification is a check that returns pass or fail, not a picture.
- A screenshot, render, video, or plot counts only when a document names
  the claim it proves and a check reproduces it. A picture without that is
  decoration.
- A test proves only what it asserts. A passing unit test is not a policy
  qualification result.
- Name a test after the observable requirement or safety invariant it proves.
  `test_policy_rejects_stale_actuator_command` says what failed;
  `test_validation` does not.
- Use fixed seeds and store the parameters for every stochastic test or
  scenario.
- The local check is the one named in `AGENTS.md` — the pre-commit gate. It runs
  from the `pre-commit` hook on every commit, over the staged files, so the
  commit is the run; `pre-commit run --all-files` is the whole-tree form for
  files that changed outside one. Alongside it, at most 100 focused
  simulator-neutral tests:
  `uv run --locked --extra render python -m pytest -q <file-or-node>`.
- The complete general tier and the full CI run in GitHub Actions. Do not run
  them on a developer laptop during ordinary work.
- A long-running job is monitored on a timer every three to five minutes, not
  polled continuously.
- Canonical CI decides the merge. A local pass is not a merge.
- Report the exact invocations and their outcomes in the pull request. "Tests
  pass" without the invocation is not a report.

## Scripts earn their place

A script is code with a maintenance cost. It stays only if it does one of three
things:

1. it reproduces a named acceptance result or another result the repository
   relies on;
2. it is a check that fails a real defect: formatting, linting, file size,
   vocabulary;
3. it is an operation a person performs, and an owning document explains it.

A script that does none is deleted. Git keeps it.

- A documentation check is a test, not a script. A formatting or lint check is
  a script because the tool is the check; it does not duplicate a test.
- A one-off that produced a picture once is deleted.
- A script that writes stored data names what it writes and the invocation
  that reproduces it.
- Scripts that pre-prove how a feature behaves live in
  `scripts/manual-verification/<epic>/.../<feature>/`, the same path suffix as
  its code, tests, and documents, and write their run output to the `artifacts/`
  directory beside the script, which Git ignores. The feature's
  `manual-verification.md` names its scripts, and
  [the conventions](docs-conventions.md#pairing-rules) require each to name the
  other. A script that belongs to no feature is either a check, a measurement
  run, or dead.
- A pre-proof is of that feature alone. How the features compose is judged on
  the whole job, not scripted case by case in advance; the composition is fixed
  when a real failure shows what it needs, not before.
- Shared logic lives in `src/` and is imported by the script. A script is an
  entry point, not a place to put behaviour.

## Decisions have one owner

- A feature decision goes in the feature's `ADR.md`; an epic decision in the
  epic's `ADR.md`; a decision that spans epics in
  `general-architecture/ADR.md`.
- An ordinary local implementation choice is not a decision. A decision is for
  a consequential choice that affects contracts, frames, formats,
  numerical conventions, dependencies, or several later milestones.
- There is no central decisions directory, no status line, and no deletion for
  supersession. A superseded entry keeps its text and gains the date.
- A decision is not "proposed", "accepted", or "done". It holds until a later
  entry supersedes it.

## Scope and escalation

P0 implements Python contracts, simulated behaviour, command authorization,
fakes, simulator adapters, model-worker interfaces, policy behaviour, and
evaluation stored results. It does not pull in P2 concerns: physical firmware
or motor controllers, Raspberry Pi packaging, UART, USB, or CAN transport,
native remote-supervisor applications, fleet, accounts, billing, or database
systems, hardware-in-the-loop, physical calibration, production
CAD-to-dynamics, or detailed fluid, dirt, streak, or cleaning-quality
simulation. P0 still models the contracts and failure semantics needed to
represent later physical behaviour.

Stop and ask before a change that would:

- change a product requirement or a milestone acceptance criterion;
- cross the P0/P2 line;
- weaken a safety invariant;
- introduce a major framework, external system, model provider, or deployment
  interface;
- choose between consequential alternatives the architecture reserves for a
  decision;
- require secrets, external approval, physical hardware, or production data.

Do not describe an oracle-reference demo, a prototype output, a passing unit
test, or a schema-valid stub as a demonstration that a policy backed by a
learned model provider meets its bar.

## The architecture holds

- Policy and runtime code do not import simulator APIs (`mujoco`, legacy
  `genesis`). The simulator backend implements simulator-neutral contracts.
- The simulator backend owns reset, stepping, and simulation time. Policy and
  scenario behaviour never depend on wall-clock progression.
- AI/ML produces bounded policy proposals. Command authorization decides whether
  a policy proposal is current, authorized, stable, collision-free, and
  executable.
- Low-confidence, stale, missing, or safety-relevant uncertain input is rejected
  with a reason code.
- Workflow state and physical mode are separate dimensions. Chassis drive and
  mast operation are mutually exclusive in v1.
- Semantic inference and enforcement are separate. A prompt or a learned policy
  alone never authorizes motion.
- Runtime contracts use stable semantic identifiers, not simulator indexes.
- Structured events, faults, and command-rejection reasons are preferred over
  formatted messages.
- A stochastic test or scenario uses a fixed seed and stores its parameters.

## Hot loops are computing code

- Every per-step, per-control-tick, per-frame, per-particle, and per-entity loop
  is high-performance code.
- A hot-loop iteration applies changed actuator targets, advances the owning
  clock or solver, and collects the minimum coherent measurement for same-tick
  control or safety. Batch simulator reads and writes; transfer each required
  tensor to the CPU at most once; reuse one sequence-scoped sample.
- Do not run planning, scene traversal, geometry work, broad policy observation
  building, Pydantic data-model creation, diagnostic aggregation, formatted
  logging, rendering, encoding, filesystem or network I/O, or repeated
  device/host conversion in a hot loop.
- Safety is never deleted, deferred without a bound, or weakened for speed. If a
  required safety signal is expensive, define a narrow measured input and a
  bounded reducer for the hot loop, then diagnose outside it.
- New hot-loop work needs profile or benchmark measurements: frequency, wall
  time, synchronization and transfer count, and allocation. Add a regression
  test that counts expensive simulator reads and writes or bounds step time.
- A change to scene build, entity creation, solver participation, or a step-time
  budget reports its measurement with the change: scene setup and build time,
  total duration, peak memory, the machine, the seed, and the scenario
  parameters. A number without its conditions cannot be compared with the next
  one.
- Prefer two rates: a fixed-rate mechanism and safety loop, and slower
  event-driven policy, telemetry, diagnostics, and stored results. Cross-rate
  data carries simulation sequence and time, validity, freshness, and rejection
  semantics.
- Wall-clock timing never determines simulation or policy behaviour.
- Scene-scale numeric code follows the quality standards: cross once into
  contiguous arrays, use structure-of-arrays or NumPy broadcasting, and do not
  allocate Pydantic data models or run scalar pair loops at scene scale.

## Python and data models

- Python 3.12 or later. `uv` for dependencies; `ruff` for formatting and
  linting; `pyrefly` for type compatibility. Do not add a competing formatter,
  linter, type checker, package tool, task runner, validation library, or test
  runner without a stack decision.
- Every production function is explicitly annotated. Ruff enforces annotation
  presence, and Pyrefly checks that the types fit; see
  [general-architecture ADR 01](general-architecture/ADR.md#01-ruff-is-the-only-python-quality-tool)
  and
  [general-architecture ADR 03](general-architecture/ADR.md#03-pyrefly-checks-type-compatibility).
- Use Pydantic at network, model provider, file, configuration, simulator, and
  hardware edges. Use lighter typed structures for trusted internal high-rate
  data, and never route image, tensor, or simulation data through Pydantic for
  internal structure.
- Every data model passed between functions is explicit. Every function accepts
  and returns a typed data model unless the value is genuinely dict-like.
- Do not use a freeform dict for developer convenience. A dict is for genuinely
  dict-like data, such as a third-party request; type a JSON or request value at
  the edge before it moves inward.
- Prefer Pydantic data models over dataclasses. Prefer `StrEnum` over `Literal`
  for a fixed set of strings.
- Every Pydantic field has `Field()`. Strings need `min_length` and
  `max_length`; numerics need the applicable `gt`, `ge`, `lt`, or `le`; defaults
  belong in the field, not in a caller.
- UUIDs are native UUIDs in Python and in storage, never strings. Use `UUID4`
  for random IDs, `UUID5` for IDs that must stay the same for the same input,
  and bare `uuid.UUID` only when the version is not fixed.
- Use typed notation: `data_model.field`, not `data_model["field"]`, in typed
  code.
- Prefer a constructor over `model_validate`. The code is mutable unless the
  application requires otherwise; mutate the field in place instead of calling
  `model_copy`.
- Use `match` over a long `if` chain.
- Do not duplicate code. Overwrite the existing implementation when changing it.
- Keep files under 800 lines; 1,200 is a hard failure. A change that adds a
  thousand lines to an existing feature is a design warning, not a triumph.
- Keep a directory at 10 entries or fewer, counting its files and its immediate
  child directories. A feature earns its own directory before its parent grows
  past that. [Docs conventions](docs-conventions.md#size) holds the table, the
  exemptions, and the rule for a directory that is already over the limit.

## Tests and evaluation

- Software logic gets unit tests beside the code. Delivered behaviour gets
  integration tests. Policy quality and learned-policy quality get capability
  evaluations, not a count of which lines a test executes.
- An end-to-end test is the whole path with only an external paid endpoint
  mocked. It decides whether a major feature is delivered.
- `tests/general` is simulator-neutral. It does not import or start a simulator,
  build a scene, step, render, or tear one down. Simulator tests live in their
  own tier and keep their own process.
- Use `hypothesis` for property-based and stateful tests where a workflow state,
  geometry, stability, or generated scenario benefits from it.
- A test that cannot fail is decoration. Add the failure case, not only the
  successful path.
- A test name states the requirement or safety invariant it proves.
- Unit tests are not listed in `testing.md`; that file lists end-to-end and
  integration tests only.

## Evaluation integrity

- A policy qualification suite is chosen and frozen before any result is seen.
  Once it has produced a result it is regression data and cannot be used as a
  policy qualification suite again; the next attempt uses a new preregistered
  held-out policy qualification suite.
- Count every completion-eligible job attempt: successes, timeouts, model
  provider failures, safe autonomous-incomplete outcomes, and missing results.
  Never rerun, drop, relabel, or replace a failed attempt to improve the rate.
- Do not tune on the policy qualification suite. A result below the 90% bar
  routes to a named reliability-remediation batch and the earliest owning
  source.
- A data-adequacy audit runs against the exact revisions consumed. A failed
  audit suspends downstream acceptance until the earliest source is fixed and
  the dependent stored results are regenerated.
- When work with a learned policy reveals inadequate scenes, labels,
  calibration, temporal alignment, trajectories, job specification, or data
  plumbing, stop the downstream work and repair the earliest owning source. Do
  not filter failures, inject oracle truth, hard-code examples, or narrow the
  scope to keep the current milestone moving.

## Learned-policy work

Every task that trains, adapts, or evaluates a learned policy names:

- the business hypothesis;
- the material responsibility of the model-backed prediction;
- the weight revision, its weights and license, and where they came from;
- the data and its splits;
- the training, adaptation, or checkpoint method;
- the inference compute and latency;
- the actual non-learned baseline;
- the recorded human expert, or an oracle-truth bound where a capability can be
  isolated;
- the ablations;
- the downstream policy effect.

Capture every call to a model provider: internal reasoning, the visible output,
and the tool calls. Store them so a later reader can reconstruct the call
without the original process.

A prediction origin that reads oracle truth or performs an episode replay is a
development tool. Its result does not prove that a model-backed prediction
works.

## Logging and stored results

- Use `structlog`. Application code does not call `logging.getLogger(...)`
  directly.
- Logs are append-only JSONL. A manual-verification entry point writes its
  readout under `robot-cleaner-logs/` in the system temporary directory, so a
  chatty run cannot fill the checkout's filesystem; `ROBOT_CLEANER_LOG_DIR` and
  the entry point's `--logs-path` name another location. Each run begins with
  `runtime.run_started`, which records the seed and the run start.
- Bind context identifiers: run, scene, robot, job, request, and weight
  revision.
- Log stable event names and structured fields, not a formatted message that
  hides the values.
- Large images, tensors, and video are not logs. Log the stored data path and
  its metadata.
- Each stored result has one record reader: the policy, training, or the
  evaluator. The reader decides the type, path, and serializer. The three are
  physically separate.
- Every stored result has a writer and a reader. A stored result no one reads
  is deleted, not documented.

## Mechanical changes

- A mechanical change that touches three or more files is one script, not a long
  series of edits. Renames, repeated patterns, formatting, and codemods are one
  reviewable diff.
- The script fails loudly. Count the matches before writing; abort on zero or an
  unexpected count.
- Verify with `rg`: the old pattern returns nothing outside the intended
  leftovers, the new pattern has the expected count, and the type, lint, and
  focused tests pass for the touched files.
- Search with `rg`, not `grep -r`. It respects `.gitignore`, is faster on a
  large tree, and gives `-l`, `-c`, `-F`, `-A`, `-B`, and `--glob` without a
  second tool in a pipe.
- Prefer a correct exact-match edit over a broad regular expression. A script is
  a tool for a batch, not a license to sweep.
- Do not combine a mechanical rename with a behaviour change in one commit.

## Worktrees and pull requests

- One feature branch and worktree per coherent changeset. The primary checkout
  stays on `main`.
- Fetch `origin`, then create the worktree from the intended base with
  `scripts/create_worktree.sh <branch> [base]`.
- Work, test, commit, push, and open the pull request from the feature worktree.
- A pull request states the requirement, the validation steps, the stored
  results it produces, the work it defers, and what the reviewer should focus
  on.
- Link dependent pull requests and name their merge order.
- Never commit `.env` files, credentials, virtual environments, dependency
  trees, caches, generated simulation output, learned-policy weights, or runtime
  status.
- A commit message says what changed and why. The pull request says how it was
  verified.

## Definition of done

A change is done when all of these hold:

- formatting, linting, annotation, and file-size checks pass;
- unit tests cover the logic and integration tests cover the delivered
  behaviour;
- an end-to-end test covers the epic, with only an external paid endpoint
  mocked;
- tests cover the successful path and at least one meaningful failure;
- stochastic tests and scenarios use fixed seeds and store their parameters;
- simulation workflows use simulation time, not wall-clock time;
- data models, stored results, paths, and functions are named in the owning
  documents;
- the canonical documents are updated when a contract, behaviour,
  configuration, operating assumption, or the architecture changes;
- structured faults and command-rejection reasons are emitted where behaviour
  can fail;
- the change commits no secrets, runtime status, caches, large simulation
  output, or learned-policy weights;
- an executable demonstration or experiment record exists when the milestone
  requires one;
- the owning data-adequacy audit passes against the exact revisions consumed.

## What this document does not own

- The tree:
  [general-architecture/file-trees.md](general-architecture/file-trees.md).
- The document set: [docs-conventions.md](docs-conventions.md).
- The words: [glossary.md](glossary.md).
- The product: `prd.md`.
- The build order: `development-plan.md`.
- What is true now: `development-context.md`.
