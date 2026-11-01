# Policy qualification decisions

Numbered decisions owned by the policy qualification feature. The entry format
is in
[the docs conventions](../../../docs-conventions.md#decisions).

The counted job attempt rule and the one-run rule are product requirements
([`AUT-009`](../../../prd.md#autonomy),
[`ENV-011`](../../../prd.md#p0-scene-policy-qualification)), not local choices,
so they are stated in [the requirements](requirements.md) and
[the architecture](../../architecture.md) rather than recorded here a second
time.

## Open questions

- How is the 95% confidence interval computed from the counted attempts?
- What table shape does the report publish?
- What does the report hold for a quota with too few attempts to report a rate?
- What reservation rule does the challenge set use, given that its manifests are
  physically impossible or fault-only?
- How is a quota predicate derived from compiled geometry?
- Where is that derivation recorded?
- What determinism test does the frozen policy qualification suite use — run the
  same manifest twice and compare the trace, or compare a hash of the job
  record — and does it pin the contact solver and thread count? It changes the
  policy qualification suite's determinism test.
- Does a mechanism pass with a script-supplied window target count as a job
  attempt, or only a policy attempt that reads the job specification? It changes
  the counted-attempt definition and what a recorded mechanism pass may claim.
