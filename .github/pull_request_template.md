<!-- rumdl-disable-file MD041 -->

## Outcome

Describe the observable behavior or repository capability delivered by this pull
request.

## Requirements And Decisions

- Requirement or architecture references:
- Task specification or issue:
- Decision records created or changed:

## Scope

### Included

-

### Deliberately deferred

-

## Safety And Architecture

- [ ] Policy/runtime code remains independent from Genesis APIs.
- [ ] Model-backed prediction output remains behind fixed-rule safety
      authorization.
- [ ] Simulation behavior uses simulation time where applicable.
- [ ] Stale, missing, or uncertain safety inputs are refused with a reason.
- [ ] The P0/P2 split remains intact or an approved change is documented.
- [ ] Canonical documentation matches the implemented behavior and contracts.
- [ ] No secrets, virtual environments, caches, trained weights, or generated
      runtime output are included.
- [ ] Not applicable items above are explained below.

Notes:

## Validation

List exact CLI invocations and results.

```text
uv run --locked pre-commit run --all-files
```

## Demonstration Or Evaluation Outputs

Link or describe executable demonstrations, scenario manifests, seeds, parameter
revisions, reports, screenshots, or other review material. Write
`Not applicable` when this change does not produce such an output.

## Reviewer Focus

Identify the contracts, safety invariants, failure paths, numerical assumptions,
or tradeoffs that deserve particular scrutiny.
