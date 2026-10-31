# Review: runtime and evaluation epics

Read: `docs/runtime/` (README, architecture, safety-review, ADR, experiments,
all three features) and `docs/evaluation/` (README, architecture, ADR,
experiments, qualification, job-records), checked against
`src/robot_cleaner/runtime/`, `src/robot_cleaner/contracts/control/`,
`src/robot_cleaner/evaluation/`, `tests/general/runtime/`,
`tests/general/simulation/test_safety_authority.py`, `tests/qualification/`, and
`docs/prd.md`. Two findings were reproduced by running the code; the repro is
described in the finding.

Order is the order I would refuse to merge in.

## Status

All eight findings are open. Their code-side actions are in
[the ledger](../../../docs/todo/README.md): the fault latch, the per-actor
sequence, per-input freshness, the keepalive, the missing-result writer, and the
sealed-run state, beside the two rows it already carried.

## Findings

- RT-1 — runtime/architecture.md `## Failure behaviour`
- RT-2 — runtime/features/command-authorization/data-models.md `## Invariants`
- RT-3 — runtime/architecture.md `## Failure behaviour` ("An expired input is never stretched")
- RT-4 — evaluation/architecture.md `## Failure behaviour`
- RT-5 — evaluation/features/policy-qualification/requirements.md "The seal holds in both directions"
- RT-6 — runtime/features/control-loop/requirements.md 5
- RT-7 — runtime/README.md `## Closes when`
- RT-8 — runtime/features/command-authorization/data-models.md `## Enums`

---

## RT-1 · runtime/architecture.md `## Failure behaviour`: a fault is a workflow state, so it can only be entered from four states and only left through an e-stop

**The claim.** The failure table says "A fault is raised | halt, `FAULT` workflow
state, `FAULT_LOCKOUT` physical mode", unqualified by the state the machine was
in. Two paragraphs later: "A fault ... stops it, forces `FAULT_LOCKOUT`, and
needs a reset from `FAULT` before the workflow can leave `DISABLED`." The same
section says leaving `E_STOP` "returns the workflow to `DISABLED` and, from
`FAULT_LOCKOUT`, the physical mode to `TRANSPORT`".

**The objection.** A fault is modelled as one more value of the workflow state,
so entering it is governed by `WORKFLOW_TRANSITIONS` in
`runtime/control/state_machine.py`. That table has no edge into `FAULT` from
`PAUSED`, `DISABLED`, or `BOOTING`. `RuntimeController.raise_fault` halts first
and then calls `transition_workflow(FAULT)`, which raises `ValueError` for those
states, so the halt happens and *nothing else does*: no `runtime.fault`, no
`FAULT_LOCKOUT`, no lockout. Reproduced: boot, `MANUAL`, `enter_mobility`,
`pause()`, then `raise_fault(FORCE_SPIKE)` returns
`invalid workflow transition: PAUSED -> FAULT` and leaves `PAUSED` / `MOBILITY`,
which is resumable.

This is the state the cleaning workflow actually reaches first. A stability
refusal emits `cleaning.fault` (`SAFETY_GATE_REJECTED`) and calls
`_pause_for_intervention()`, so the workflow is `PAUSED`; the next
`FORCE_SPIKE` or `ACTUATOR_LIMIT` through `inject_fault` is the fault that never
locks out. The machine is left paused with a live fault, the fault is unrecorded,
and `resume` is still legal.

The other direction is the field deadlock the brief asks about. A fault raised
from `MANUAL` correctly locks out; pressing the e-stop then moves the workflow to
`E_STOP` while `FAULT_LOCKOUT` stays. `reset_e_stop` then moves the workflow to
`DISABLED` *and* the physical mode to `TRANSPORT`, silently performing the fault
reset. If it did not, the machine would be stuck: `reset_fault` requires
workflow `FAULT`, which the machine has already left, and nothing else can leave
`FAULT_LOCKOUT`. So the current graph avoids a deadlock only by letting an e-stop
press-and-release acknowledge a fault nobody inspected. Reproduced through the
public API: `FAULT`/`FAULT_LOCKOUT` -> `activate_e_stop` -> `reset_e_stop` ->
`DISABLED`/`TRANSPORT` -> `enable_manual()` -> `MANUAL`.

Consequence: the runtime epic's own closing rule ("no runtime fault" in a counted
attempt) cannot be shown from the record, because a fault in `PAUSED` writes no
record. And the product's "nothing resumes by itself" is false for exactly the
faults that follow a refused pass.

**Alternatives.**

- A: The fault is a latch, not a workflow value. `raise_fault` always succeeds,
  sets `FAULT_LOCKOUT`, and records the fault; `reset_fault` is accepted from any
  state, including `E_STOP` and `DISABLED`, and is the only thing that clears the
  latch. The e-stop reset then only clears the emergency stop.
- B: Keep the fault as a workflow state and add `PAUSED -> FAULT`,
  `DISABLED -> FAULT`, and `BOOTING -> FAULT` edges, and make `reset_e_stop`
  return to the state it left rather than to `DISABLED`, so `reset_fault` stays
  reachable.
- C: Keep the code and say in `architecture.md` that a fault is only raised from
  the four motion states, that an e-stop cycle acknowledges a fault, and that a
  fault raised while paused is a documented no-op.

**Question for the owner.** Is a fault a latch that outlives the workflow state,
or is it a workflow state that an e-stop cycle is allowed to clear (A, B, or C)?

**If answered A.** `raise_fault`/`reset_fault`/`reset_e_stop` change, the
`WorkflowState` table loses `FAULT`, and
`runtime/architecture.md#failure-behaviour` plus the glossary `Fault` entry
describe the latch.

---

## RT-2 · runtime/features/command-authorization/data-models.md `## Invariants`: one accepted-sequence counter cannot serve three actor streams

**The claim.** `SemanticCommand.sequence_id` is "the position of this actuator
command in its actor's stream" (`## Models`). The invariant says "Acceptance
remembers the sequence, and the next actuator command from any actor must be
higher", and "Sequence numbers are not reused after a refusal, because a refusal
does not consume one."

**The objection.** `RuntimeSafetyGate.last_accepted_sequence_id` is one integer
for all actors. The doc says the number is per actor and requires the next number
from any actor to be higher; both cannot hold. Reproduced: with remote active and
one accepted remote drive at sequence `500`, a local override halts the machine,
takes the source, and then local commands `42` and `43` are both refused with
`SEQUENCE_OUT_OF_ORDER`. The field technician's recovery path is therefore dead
on arrival: local precedence stops the robot and then rejects every local
command until the panel's own counter passes whatever the remote session reached.
That is the one moment the local source exists for.

The same invariant contradicts itself: a refusal that does not consume a
sequence leaves the sender free to resend the same number, which is reuse.

`tests/general/simulation/test_safety_authority.py` masks this: it increments
one counter across both actors
(`test_local_override_and_remote_lockout_define_control_source_precedence` sends
local `2` after remote `1`).

**Alternatives.**

- A: One counter per actor, keyed by `CommandAuthority`, checked against that
  actor's own last accepted value; the invariant becomes "the next command from
  the active actor must be higher".
- B: One global counter owned by the runtime and stamped onto the command at
  acceptance, so no actor supplies a sequence at all; replay and reordering are
  then prevented by the runtime's own numbering.
- C: Keep one counter and say that the source handover resets it, accepting that
  a late command from the losing actor is refused by the authority label rather
  than by the sequence.

**Question for the owner.** Is the sequence per actor (A), per machine (B), or
reset on handover (C)?

**If answered A.** The invariant, `CommandRejectionReason.SEQUENCE_OUT_OF_ORDER`
wording, `RuntimeSafetyGate` state, and the source-handover test change; the
panel's counter becomes load-bearing.

---

## RT-3 · runtime/architecture.md `## Failure behaviour` ("An expired input is never stretched"): one 0.5 s bound is asserted for five inputs that are produced at four different rates

**The claim.** "An actuator command, a safety input, and a support-load or wind
measurement each carry the simulation time they were taken at, and each expires
after 0.5 s." The same number is in
`command-authorization/requirements.md` 4,
`control-loop/requirements.md` 3, `stability/requirements.md` 5, the
`CommandRejectionReason` table, `config/stability/p0-feasibility-v1.json`
(`wind_freshness_s`, `support_freshness_s`), and the glossary `Freshness bound`.
Nothing in the tree gives a reason for 0.5 s.

**The objection.** At 100 Hz the adapter supplies `SafetyInputs` on every step;
the doc calls it "the measured safety input the adapter supplies each step". A
0.5 s bound therefore tolerates fifty consecutive steps of motion on a frozen
measurement, and `STALE_OBSERVATION` is the refusal that is supposed to catch a
lost safety channel. The support load is the sharper case: `left_support_load_n`
and `right_support_load_n` are the only evidence that the outriggers are loaded,
`ARM-011` refuses mast operation without them, and
`stability/requirements.md` says "a support with no measurement is refused rather
than assumed to carry its share". A 0.49 s-old load is assumed to carry its share
for as long as the window lasts, which is the assumption the same document
refuses one paragraph earlier. A policy command issued by a model at 1-2 Hz
genuinely needs hundreds of milliseconds. The wheel at 100 Hz needs one or two
steps.

The number also appears once as the implementation of something else:
`RuntimeController.check_watchdog` uses `safety_gate.maximum_command_age_s` as
the keepalive timeout, so the "freshness bound" quietly owns two unrelated
decisions (see the keepalive finding).

**Alternatives.**

- A: A per-input bound stated where the producer lives: safety input at two
  mechanism periods, support load and wind in the stability parameter set (they
  already are), command age derived from the policy's invocation period, and the
  keepalive as its own named constant.
- B: One bound, but derived from the slowest legitimate producer and stated as
  such, with the measured safety input refusing on the *first* missed step rather
  than on age.
- C: Keep 0.5 s everywhere and write the sentence that justifies it (which
  quantity it protects and what failure 0.2 s or 1.0 s would cause), so the next
  reader does not have to guess.

**Question for the owner.** Does the safety input expire on a missed step (A), at
a bound derived from the policy's rate (B), or at 0.5 s for a reason we should
write down (C)?

**If answered A.** `RuntimeSafetyGate` takes separate bounds from the stability
parameter set and the controller, `control-loop/requirements.md` 3 and the
glossary `Freshness bound` lose the number, and the stability config keeps
`wind_freshness_s`/`support_freshness_s`.

---

## RT-4 · evaluation/architecture.md `## Failure behaviour`: a missing result is both a counted failure and a reason to refuse to publish

**The claim.** `architecture.md` says "An outcome is never inferred from the
absence of a record. A missing result ... is a recorded failure", and then, two
paragraphs later, "The report refuses to publish when ... an attempt is missing".
`qualification/requirements.md` acceptance says the opposite of the second:
"Given a completion-eligible manifest whose attempt produced no result before the
run closed ... then exactly one attempt with a failure outcome is in the set, and
its absence from the records lowers the rate rather than removing it."
`prd.md` `## Acceptance` agrees with the acceptance test: "a timeout, a crash, a
missing result ... all count as failures".

**The objection.** These are incompatible for the most likely failure of a
100-job run: the provider dies at job 40. One reading scores 40 successes and 60
counted failures, publishes 40%, and keeps the suite's outcome. The other reading
publishes nothing at all, which is not a result and so cannot be a failed result
either.

The rule also has no producer. `job-records/storage.md` `## Records` names "the
attempt's evaluator" as the writer of the job record, and
`qualification/data-models.md` says the counted attempt's `outcome` is "the
`JobOutcome` read from the [job record]". An attempt that produced no result has
no evaluator and no row, so nothing can read the outcome that the acceptance test
requires. Today `counted` is not even a field on `JobEvaluation` (the ledger
records this), and the one value that could describe the case,
`JobOutcome.NOT_EVALUATED`, is defined as "carries why and no job id", which
reads like a row that may leave the denominator rather than one that fails in it.
Neither document says whether `NOT_EVALUATED` counts.

**Alternatives.**

- A: The *runner*, not the attempt's evaluator, owns the close of every manifest
  window: it writes the row with `FAILED` + `MISSING_RESULT` when the attempt
  produced nothing, so "every completion-eligible manifest contributes exactly
  one attempt" has a producer and the report never has to refuse for this reason.
- B: Nothing is fabricated. `NOT_EVALUATED` is a counted failure by definition,
  the report synthesises the counted attempt from the manifest and the absent
  row at aggregation time, and the job record stays evidence rather than
  accounting.
- C: The report keeps refusing to publish, "a missing result counts as a failure"
  is deleted from the acceptance text and the prd, and an interrupted run is
  declared a void run (see the seal finding).

**Question for the owner.** Does the runner close every manifest window and write
the failure row (A), does the report count an absent row as a failure (B), or
does an interrupted run publish nothing (C)?

**If answered A.** `job-records/storage.md` names the runner as writer,
`JobOutcome` gains the missing-result case or `reason_codes` carries
`MISSING_RESULT`, `counted` becomes required, and
`evaluation/architecture.md#failure-behaviour` drops the refusal clause for a
missing attempt.

---

## RT-5 · evaluation/features/policy-qualification/requirements.md "The seal holds in both directions": a partially executed sealed run has no defined outcome

**The claim.** "Before the run, outcomes are not available to whoever selects the
manifests. After it, the result is kept and that qualification suite is never
used as one again." `storage.md` `## Retention`: "A qualification suite is frozen
before the run and kept after it. It is never reserved again once it has produced
a result." `prd.md`: "A failed sealed qualification is a kept result: it cannot be
tuned or retried in place."

**The objection.** Neither document defines what happens to a run that starts and
does not finish: the simulator host dies, the provider is down for an hour, the
process is killed at job 63. Two readings are both consistent with the text, and
they are opposite.

- If the suite is consumed, an infrastructure outage destroys a 100-job suite
  and the next candidate needs a fresh one. Nothing distinguishes "the model
  could not answer" from "the machine running the model fell over", so a flaky
  provider can burn suites indefinitely and the burn never appears as anything
  but a low rate or a refused report.
- If the suite is not consumed because it "produced no result", then 63 outcomes
  were visible to the team and the same suites may be run again. That is the
  tuning the seal exists to prevent.

The `prd.md` sentence "A physically impossible or fault-only manifest may leave
the counted job attempts only when the job specification says so before any
policy result is seen" is the only exclusion rule, and it does not cover this.

**Alternatives.**

- A: A run has three outcomes, not two: published, void, and aborted. A run is
  void only if it stopped before the first attempt closed and no counted outcome
  exists; a void run may be repeated on the same suite, and the void itself is
  recorded with its cause. Anything past the first closed attempt is a published
  result.
- B: The suite is always consumed once execution begins. A pre-run readiness gate
  (the provider answered a probe, the host is healthy) is the only protection,
  and an outage burn is accepted as the price of the seal.
- C: The run is resumable only for attempts that never started, with the resume
  point frozen in the suite record before execution, so the decision is made
  blind.

**Question for the owner.** Is a run that dies before finishing void (A), always
consumed (B), or resumable from a frozen point (C)?

**If answered A.** `QualificationSuite` and `QualificationReport` gain a run
state, `storage.md` `## Retention` states when a suite counts as used, and the
`prd.md` acceptance sentence about kept results gains the void case.

---

## RT-6 · runtime/features/control-loop/requirements.md 5: "an unchanged persistent target is not resent" has no mechanism that keeps the target alive

**The claim.** Requirement 5: "Only changed actuator targets are applied; an
unchanged persistent target is not resent." `architecture.md` `## Flow` step 5
repeats it. `architecture.md#failure-behaviour` of the epic says an "expired
keepalive" halts. The keepalive has no owner, no period, and no refresh rule
anywhere in `docs/runtime/`; the only mention is that it exists.

**The objection.** In the code the keepalive *is* a command: `execute_drive` and
`execute_mast_velocity` set `last_motion_keepalive_s` only when a command is
accepted, and `check_watchdog` halts and pauses when
`clock.now_s - last_motion_keepalive_s > 0.5`. So a persistent velocity target
dies 0.5 s after the last accepted command unless the policy re-issues it, and
re-issuing it calls `environment.execute_drive` again — the exact resend the
requirement forbids. Both rules are stated as requirements, and no document says
which one the loop obeys, or who refreshes the keepalive. A policy invoked at
1-2 Hz cannot keep a drive target alive at 0.5 s without resending; a policy that
does resend violates the hot-loop rule.

This is also the mechanism `AUT-002` "communication loss" and `REM-002` "keep
enforcing local safety rules when connectivity is lost" depend on, so the
undefined period is the safety answer, not bookkeeping.

**Alternatives.**

- A: The keepalive is a loop-tick signal: the mechanism loop refreshes it while
  the installed target is non-zero and the active source last spoke within the
  command-age bound; the command stream and the keepalive are separate.
- B: There is no keepalive. A persistent target stays installed until a halt, a
  refusal, or a source change; loss of the actor is detected by command age at
  the next command and by the safety input, not by a timer.
- C: A named `motion_keepalive_s` with a stated period and a stated refresher
  (the policy must re-issue, and the no-resend rule applies only to the adapter
  write, not the command), so the requirement and the code agree on what is
  resent where.

**Question for the owner.** Is the keepalive refreshed by the loop (A), removed in
favour of command-age on the next command (B), or owned by the policy with its
own period (C)?

**If answered A.** `RuntimeController` gains a loop-side keepalive and a named
bound, `control-loop/architecture.md` step 5 and the epic's failure table say who
refreshes it, and `command-authorization/contract.md` "Do not publish" keeps the
timestamp private.

---

## RT-7 · runtime/README.md `## Closes when`: the runtime epic and `AUT-010` claim the same failure for different owners

**The claim.** The runtime epic closes when "No counted job attempt in the sealed
qualification fails because of the runtime: no safety violation, no runtime
fault, and no actuator command accepted that should have been rejected."
`prd.md` `AUT-010`: "A refusal is not a physical failure, and it is still a
policy failure when it stops an eligible job from completing."
`evaluation/architecture.md` step 7 attributes "each failure ... by its earliest
owner: ... reasoning, action, policy, runtime, safety, or evaluation".

**The objection.** A refusal that stops an eligible job has one event and three
owners. `AUT-010` pre-assigns it to the policy. The runtime epic closes only if
no attempt fails "because of the runtime", which includes a refusal the runtime
correctly made. The evaluator's attribution list offers both `runtime` and
`policy` as the earliest owner of the same refusal with no rule to choose, so the
reliability loop's first action — "repair returns to the earliest owning epic" —
is decided by whoever writes the classification.

The same clause contains a criterion that cannot fail: "no actuator command
accepted that should have been rejected" has no independent definition of
"should", so no test, report row, or reviewer can decide it.

This matters for the build order: if refusals are policy failures, the next
repair batch is policy work and the runtime epic closes; if they are runtime
failures, the runtime epic cannot close until the policy stops proposing motion
the runtime refuses, which is a runtime requirement the runtime cannot meet.

**Alternatives.**

- A: A refusal is attributed to the actor whose input it refused: a refused
  policy proposal is a policy failure, a refused operator command is an operator
  failure, and the runtime epic closes on zero *faults* and zero safety
  violations only. `AUT-010`'s sentence moves into that rule.
- B: Keep `AUT-010` and make the runtime epic's closing rule "no fault and no
  safety violation"; the "accepted that should have been rejected" clause is
  deleted as untestable and replaced by a named invariant list (each refusal
  reason has a test that it fires).
- C: The evaluator owns the attribution and the runtime epic closes on the
  attributed count, with the classification rule written into
  `evaluation/architecture.md` step 7.

**Question for the owner.** Is a refusal that stops an eligible job a policy
failure (A), a runtime fault only when a check fails to fire (B), or whatever the
evaluator attributes (C)?

**If answered A.** `runtime/README.md#closes-when` loses "because of the
runtime", `AUT-010`'s refusal sentence moves into `evaluation/architecture.md`,
and the runtime epic's exit becomes faults and safety violations.

---

## RT-8 · runtime/features/command-authorization/data-models.md `## Enums`: `WATCHDOG_EXPIRED` is a rejection reason that no check can return

**The claim.** `CommandRejectionReason.WATCHDOG_EXPIRED` is listed as "the check
that refused: the keepalive expired while motion was active; the expiry itself is
recorded as `runtime.watchdog_timeout`". The epic `architecture.md` says "the
keepalive expiry names `WATCHDOG_EXPIRED`", the glossary `Freshness bound` says
the same, and `simulation/timing.md` lists it as a freshness refusal.

**The objection.** `WATCHDOG_EXPIRED` is never returned. It is not one of the
nine ordered checks in `architecture.md#flow`, the check that runs
(`RuntimeSafetyGate._authorize_common`) cannot return it, and nothing in `src/`
references it outside the enum definition. The watchdog is a timer, not a
per-command check, so it has no place in a set whose documented meaning is "each
value names the one check that refused, in the order the check runs": a consumer
that matches exhaustively on the enum has an arm it can never reach, and a reader
of the refusal table is told a code exists that the record will never show. The
expiry is recorded as `runtime.watchdog_timeout`, which is already the complete
record. `docs/todo/README.md` has the row ("Return `WATCHDOG_EXPIRED` ... or
change the glossary and the check"), so the owner already knows the mismatch; the
ledger does not say which of the three documents is wrong when the code cannot
produce the value at all.

**Alternatives.**

- A: Delete the value from `CommandRejectionReason`, and let
  `runtime.watchdog_timeout` be the only record; fix the three sentences that
  name it.
- B: Keep the value and make it real: latch the expiry and return
  `WATCHDOG_EXPIRED` on the next command from the source that went quiet, so the
  actor learns why it was stopped instead of only the log reader.
- C: Keep the value and add a tenth row to the ordered check table that reads the
  latch, so the enum has a documented check behind it.

**Question for the owner.** Is the watchdog a record only (A), a refusal the next
command receives (B), or a tenth ordered check (C)?

**If answered A.** `faults.py`, the `CommandRejectionReason` table, the epic
`architecture.md` sentence, the glossary `Freshness bound`, and
`simulation/timing.md` all lose `WATCHDOG_EXPIRED`, and the ledger row closes.

---

## No challenge

**`runtime/ADR.md` 01 (two dimensions).** The argument holds: one combined
dimension cannot express "paused" and "mast configured" independently, and every
check that reads a dimension can measure its own fact. The finding above is not
against the two dimensions; it is against `FAULT` living in the workflow
dimension when the fault is a latch.

**`runtime/ADR.md` 02 (one simulator-neutral port).** Sound, including the
adapter-side parked-assembly check: the open question asks whether the two checks
of one rule are duplication, and they are not the same check — the runtime reads
a reported flag, the adapter reads the measured pose, and the adapter's check is
what makes a lying flag detectable. I would close that open question with "keep
both" rather than merge them.

**`runtime/features/stability/*`.** The decisions survive a serious challenge:
a signed moment about every support edge is testable, the limiting edge is named,
the versioned parameter set makes a stored assessment comparable, and the
`50 N` front-outrigger minimum is a parameter in
`config/stability/p0-feasibility-v1.json` rather than a constant in prose. The
zero-limits-on-refusal rule is the right fail-closed shape. The `0.5 s` finding
above applies to the *freshness numbers*, not to the margin model.

**`runtime/features/command-authorization/ADR.md` 01 (authority is a label).**
I tried the brief's attack and it does not land. A stale remote request cannot
move the machine after remote is disabled (the label check refuses it), and while
remote is enabled it is bounded by command age and by the sequence rule. The
weakness is that the label is not authenticated, which the ADR states and asks
about, and which P0 does not need because there is no separate remote process to
authenticate. The label design survives; the open question is correctly placed.

**`evaluation/ADR.md` 01 and `job-records/ADR.md` 01.** Both are narrow, the
`Why` supports the decision, and the rejected alternative is the one a reader
would otherwise propose. A discriminated prediction origin is the only thing that
stops an oracle run being read as model-backed, and it is enforced in code
(`policy_evidence.py`, `EVID_MODEL_ORIGIN_MISMATCH`).

**The manifest reservation and the quota rule.** I looked for a way to pick an
easier suite and did not find one: a split is a contiguous seed range, so a suite
that is short a quota is *extended*, never re-drawn, and the only choice is where
the range ends. More jobs is the direction that makes the suite harder, not
easier. This survives.

---

## Where the documents and the code disagree

Not findings, or already owned by `docs/todo/README.md`; listed because the list
is useful on its own.

- `WATCHDOG_EXPIRED` is defined and documented in three documents and the
  glossary and returned by nothing. Ledger row: "The freshness-bound reason
  code".
- The stability refusal record. `safety-review.md` says a stability refusal keeps
  `stability_margin_nm`, `limiting_support_edge`, and `parameter_revision` so a
  reader can recompute it. The code writes `cleaning.fault` with `fault_code` and
  a string `detail` (`pane_cleaning.py::_emit_fault`); the assessment is not
  persisted. Ledger row: "The stability refusal record".
- The counted set. `qualification/data-models.md` builds `CountedJobAttempt` from
  a `counted` field on the job record; `JobEvaluation` has no such field. Ledger
  row: "The counted field".
- The job record's name. The feature's `data-models.md` calls the model "Job
  record"; the code, the glossary `In code:`, and
  `general-architecture/data-models.md` call it `JobEvaluation`. Nothing in code
  is named `JobRecord`, so a reader cannot tell the two are one model. Doc
  convention: "spelled the same in the specification, the code, and the tests".
- The qualification machinery does not exist. `CountedJobAttempt`,
  `JobConditionQuota`, `QualificationSuite`, `ManifestReservation`,
  `QualificationReport`, and any report arithmetic have no implementation in
  `src/`; `tests/qualification/` holds one environment-evidence test, and the
  sealed E2E named in `qualification/testing.md` is marked "Planned". Documents
  ahead of code is allowed here; the evaluation epic's exit condition cannot be
  evaluated until that changes.
- `runtime.e_stop` carries an `active` field that is only ever emitted `True`
  (`activate_e_stop` emits `{"active": True}`; `reset_e_stop` emits no e-stop
  event at all). A boolean whose other value is unreachable makes the field a
  constant, and the record cannot show the stop was released.
- `command-authorization/testing.md` labels
  `test_cross_mode_drive_mast_and_water_commands_never_reach_adapter` as E2E
  under a `FakeEnvironment`. `docs-conventions.md` defines an end-to-end test as
  the whole path with only the paid endpoint mocked, and the test's own `Mocked`
  section says it "proves the authority path and not the machine". It is an
  integration test.
- Two command-authorization tests are marked "Planned" and do not exist (the
  precondition test and the replayed-sequence test); the ledger row "Uncovered
  refusal reasons" already names the three uncovered reasons.
- `RuntimeSafetyGate` re-checks `safety is None` after the physical-mode and
  workflow checks in all three authorizers, although `_authorize_common` has
  already returned `MISSING_SAFETY_OBSERVATION` for it. Dead branches, not a
  behaviour difference.
- `safety-review.md` `## How a person reads one` numbers two consecutive items
  `4.`.
