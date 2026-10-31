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
