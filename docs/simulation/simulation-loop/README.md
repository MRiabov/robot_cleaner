# The simulation loop

The cycle that runs one episode: it advances simulation time, drives the policy
and runtime chain, and records what happened. It is the simulation epic's
published entry point, not a step in the scene build and not its
`infrastructure/`.

## Why it is not a step

[The scene build](../steps/00-end-to-end.md) is a sequence of stored-data steps
and ends at a live `EnvironmentSession` ([loading](../steps/02-loading.md#out)).
The loop consumes that session and produces the
[episode trace](../../evaluation/features/job-records/README.md) and the
[job record](../../evaluation/features/job-records/README.md). A step transforms
stored data; the loop is a control cycle over a live scene, so it has no
contract row in [the step contracts](../steps/io-contracts.md).

`infrastructure/` is the epic's machinery that no other epic imports. The loop
is the opposite: the
[policy qualification runner](../../glossary.md#policy-qualification-runner)
imports it, so it is a published entry point.

## One iteration

1. The session returns the measured runtime state snapshot at the current
   simulation time.
2. [The policy observation binding](../architecture.md#flow) turns it into a
   policy observation with the source identity attached.
3. [The policy decision cycle](../../policy/architecture.md#flow) runs and
   produces the next policy proposal, or none.
4. [The runtime](../../runtime/architecture.md#flow) authorizes or refuses the
   policy proposal, with a reason code.
5. The authorized part executes through the session; a refused policy proposal
   executes nothing.
6. The loop records the policy observation, the policy proposal, the
   authorization, the actuator command and its result, the faults, and the
   events, aligned on simulation time.
7. [The job workflow](../../policy/features/window-order/README.md) says whether
   the episode continues, ends, or stops for an intervention.

The order is acyclic within one iteration, and the loop repeats it. That is why
it is not a step in the scene build.

## Episode and job attempt

An [episode](../../glossary.md#episode) is the recorded run; a
[job attempt](../../glossary.md#job-attempt) is the counting unit. A full job
run is one episode, and a feature-level run such as one pane pass or one route
is also an episode. The policy qualification runner calls the loop once per
manifest, so that episode is the counted attempt; a demo or verification
episode is recorded and not counted.

## The two rates

The loop joins the two rates in [timing](timing.md#two-rates): the fixed-rate
mechanism and safety loop, and the slower policy, telemetry, and diagnostics
work. Policy inference is asynchronous; a prediction that arrives after its
simulation-time window is refused, and the episode records fewer decisions
rather than waiting.

## What it does not own

- the policy decision content, which is
  [the policy](../../policy/architecture.md);
- the authorization rules, which are
  [the runtime](../../runtime/architecture.md);
- the trace and job record shapes, which are
  [job records](../../evaluation/features/job-records/README.md);
- the scene build, which is [steps](../steps/00-end-to-end.md);
- the policy qualification suite, the candidate freeze, the
  one-attempt-per-manifest rule, and the aggregation, which are
  [evaluation](../../evaluation/architecture.md).

## Entry point

One entry point, published by the simulation epic and called by
[the policy qualification runner](../../evaluation/architecture.md#flow)
once per manifest. A demo or a verification script calls the same entry point;
it does not copy the loop.

## Failure behaviour

- A refused actuator command or a refused policy proposal is recorded, not
  retried inside the episode; the episode ends with its recorded outcome.
- A missing, stale, or uncertain safety input refuses the action with a reason;
  it is never filled from a fallback.
- A prediction that misses its simulation-time window is refused and recorded;
  the loop does not wait for it.
- A crash or a timeout is one episode outcome, not a retry; the next attempt is
  a new manifest.
- The loop never uses the wall clock to decide behaviour.

## Read next

- [timing](timing.md)
- [the scene build](../steps/00-end-to-end.md)
- [the architecture](../architecture.md)
