# Superseded: Lightning CI Overflow Runners

Status: Superseded by the
[unified developer-compute platform](developer-compute-platform.md)

The temporary Lightning GitHub Actions listener topology was piloted on
2026-07-18 and rejected as the long-term CI route. Three listeners placed in
one four-vCPU Studio contended for CPU and shared dependency state; moving them
to separate Studios improved isolation but consumed the provider's finite free
credit too quickly for the expected workload.

PR #188 removes the repository provisioner and runner-name-specific workflow
branches. Lightning remains available only as the explicit developer-command
and render fallback documented in the
[Lightning Studio guide](../lightning-studio.md). Existing provider-side runner
registrations must be removed during cutover; they are not recreated by
repository tooling.

Historical scheduling evidence is retained in Git history on the
`feature/lightning-ci-runners` branch. It is not acceptance evidence for the
OVH/Hetzner platform.
