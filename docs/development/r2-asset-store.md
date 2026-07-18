# R2 development asset store

The private `robot-cleaner-development-assets` Cloudflare R2 bucket distributes
large source packages and reviewed, decimated simulation assets without adding
them to Git history or repeatedly transferring them between worktrees. Git owns
the lock manifest; R2 owns immutable blobs; ignored `data/` directories are local
checkouts and preparation caches.

This is an explicit development boundary. Runtime code, ordinary tests, and
Lightning source synchronization never fetch assets automatically. A job that
needs a pack first runs `just asset-store-fetch` against its tracked manifest.

## Local configuration

Keep the following values in the primary checkout's ignored `.env.r2`, mode
`0600`, or provide them through process environment:

```dotenv
CLOUDFLARE_S3_API_ENDPOINT=<account R2 endpoint>
CLOUDFLARE_R2_ACCESS_KEY_ID=<S3 access key>
CLOUDFLARE_SECRET_ACCESS_KEY=<S3 secret key>
```

Feature worktrees discover that primary-checkout file through Git's common
directory. Do not copy it into a commit, source archive, or command argument.
Lightning source synchronization separately compares a remote secret-file
digest and, only when needed, streams a narrowed three-variable payload over SSH
stdin into the persistent Studio at mode `0600`. It never sends
`CLOUDFLARE_ACCOUNT_ID`, the Cloudflare management API token, or secret values in
SSH argv. Those management credentials are not required by the asset commands.

The non-secret bucket and object-prefix configuration is tracked in
`config/assets/r2-development-v1.json`. Asset-store invocations append structured
records to `artifacts/development/asset-store/application.jsonl` in the primary
checkout.

## Publish a prepared asset family

Publish only a deliberately selected source package or deterministic prepared
directory. Do not publish caches, review attempts, rejected LODs, Blender
installations, provider catalog mirrors, signed URLs, or secrets.

```bash
just asset-store-publish \
  data/m8-runtime-assets/prepared/example \
  config/assets/locks/example-v1.json \
  models/example/lod0 \
  poly_haven \
  example \
  CC0-1.0 \
  https://polyhaven.com/a/example \
  source-sha256-or-provider-revision \
  m8-runtime-asset-preparation-v3
```

The publish command recursively sorts regular files, rejects symlinks and
non-allowlisted licenses, hashes every file, and uploads it under
`v1/sha256/<first-two-hex>/<sha256>`. Existing matching blobs are reused. The
manifest is written only after every object upload and metadata check succeeds.
Review and commit the manifest on the asset-owning branch.

BlendKit assets remain subject to Decision 0005: an individual asset must be
explicitly CC0 and retain its author, page, license, and source hash in the
owning catalog. R2 storage does not turn a marketplace license into permission
to redistribute it.

## Verify or fetch a lock

Verify remote existence and immutable metadata without downloading payloads:

```bash
just asset-store-verify config/assets/locks/example-v1.json
```

Explicitly fetch and hash-check a pack into ignored local data:

```bash
just asset-store-fetch config/assets/locks/example-v1.json
```

The default is the primary checkout's ignored `data/distributed-assets/`, shared
by all local worktrees and all Lightning worktrees inside one persistent Studio.
Use `just asset-store-fetch-to <manifest> <output-root>` only when a recipe needs
an explicit checkout. Valid cached files are reused. New payloads are downloaded
to a sibling partial file, verified by byte size and SHA-256, and atomically
renamed. A corrupt or incomplete download is never installed at the logical
path.

## Transfer and retention choices

Prepared GLBs, PNG/JPEG textures, ZIP source packages, and compressed USD files
usually gain little from another archive layer. Keeping them as independent
content-addressed objects enables cross-pack deduplication and transfers only a
changed LOD or texture. Provider source archives can remain compressed exactly
as supplied. If a future pack contains many small, genuinely compressible files,
measure an archive against selective fetching before changing this boundary.

Durable content-addressed objects do not use the 24-hour worktree cleanup rule:
that rule applies to remote Git worktrees, not accepted asset blobs. Unreferenced
R2 objects may be garbage-collected only by a separate manifest reachability
audit and explicit owner-approved deletion workflow.

## Initial transfer measurement

The 2026-07-18 end-to-end probe used the rejected O7 Poly Haven
`tree_small_02` review candidate only as a temporary representative payload. Its
seven prepared GLB/texture/USD/manifest files totalled `18,189,675` bytes. The
serial cold fetch took `10.18 s`; rerunning the same lock against the persistent
verified cache took `1.30 s`, an `87.2%` reduction. A four-way file transfer
trial took `10.62 s`, so it was removed rather than adding concurrency that did
not improve elapsed time.

The persistent Lightning CPU Studio independently verified all seven remote
objects through the narrowed S3 secret. The temporary manifest, fetched copies,
and R2 objects were then removed; the rejected asset was not promoted into a
durable pack. This establishes that a Studio pays the network cost once and its
subsequent worktrees reuse the cache. It does not yet measure a complete render
with an accepted pack; each owning render recipe must still include asset fetch
and artifact-return time in its normal dispatcher acceptance measurement.
