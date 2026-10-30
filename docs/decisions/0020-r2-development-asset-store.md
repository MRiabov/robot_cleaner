# 0020: Keep The R2 Development Asset Store; CI Uses GitHub Caches

Status: Accepted Date: 2026-10-29 Owner: Maksym Riabov Related requirements:
`ENV-009`, `ENV-010` Related architecture:
[Simulation architecture](../software/simulation/architecture.md) Related
decisions: [0015](0015-github-scheduled-salad-compute.md)

Keep the private `robot-cleaner-development-assets` R2 bucket as the development
asset store. GitHub Actions cache and artifacts carry CI state; R2 never serves
CI overlays or CI artifacts.

Why: the store exists to keep large source packages and prepared assets out of
Git history and out of worktree-to-worktree copies. That reason survives the
removal of the distributed Salad pool; the assets are still too large for Git
and still shared across worktrees. The original distributed-CI justification
does not survive, so the CI transport half - source overlays, presigned artifact
URLs, and `object_store.py` - is deleted. GitHub's cache and artifact service
sit next to the runner and need no bucket or credentials.

Rejected: deleting the store (loses the content-addressed asset record and
forces assets into Git or ad hoc copies); keeping R2 as CI transport
(unnecessary credentials, a network hop, and a service the runner already
provides).

Consequences: `.env.r2` remains the only credential file; runtime, ordinary
tests, and CI never fetch implicitly; the lock manifests stay tracked;
`simulation/assets/` moves to `simulation/infrastructure/assets/`; the
asset-store document becomes `infrastructure/assets.md`.
