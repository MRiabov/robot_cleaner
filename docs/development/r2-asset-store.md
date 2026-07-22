# R2 development asset store

The private `robot-cleaner-development-assets` Cloudflare R2 bucket distributes
large source packages and reviewed, decimated simulation assets without adding
them to Git history or repeatedly transferring them between worktrees. Git owns
the lock manifest; R2 owns immutable blobs; ignored `data/` directories are local
checkouts and preparation caches.

This is an explicit development boundary. Runtime code, ordinary tests, and
Lightning source synchronization never fetch assets automatically. A job that
needs a pack runs `just asset-store-fetch` against its tracked manifest, or uses
an owning render recipe whose explicit first phase requires and materializes
that manifest.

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

## Publish and reuse the complete O8 catalog

The producer path is deliberately separate from the render path. Run source
acquisition, Blender export where required, normalization, and decimation once:

```bash
just prepare-m8-o8-imported-catalog \
  artifacts/milestone-8/o8-imported-catalog \
  .env \
  blender
just asset-store-publish-o8-catalog \
  artifacts/milestone-8/o8-imported-catalog \
  config/assets/locks/m8-o8-development-v1.json \
  prepared-catalogs/m8/o8/development-v1 \
  QUICK_PIPELINE_REVIEW
just asset-store-verify config/assets/locks/m8-o8-development-v1.json
```

The O8 publisher validates the complete consumer profile, writes portable
catalog/runtime manifests, gathers their exact GLB, USD, and texture closure,
and preserves provenance per family. The lock is written only after all objects
are present. It contains no producer-cache paths or retained source archives.

Consumers can validate the materialized catalog without preparing anything:

```bash
just asset-store-fetch-o8-catalog \
  config/assets/locks/m8-o8-development-v1.json
```

The real development render has the same required materialization phase:

```bash
just render-dispatch render-m8-o8-imported-development \
  artifacts/milestone-8/o8-imported-development \
  'config/assets/locks/m8-o8-development-v1.json artifacts/milestone-8/o8-imported-development'
```

M8 acceptance review must select the fail-closed 13-family profile explicitly:

```bash
just render-dispatch render-m8-o8-imported-development \
  artifacts/milestone-8/o8-imported-acceptance \
  'config/assets/locks/m8-o8-development-v1.json artifacts/milestone-8/o8-imported-acceptance M8_REVIEW'
```

It passes the materialized catalog root directly to Genesis. There is no
cache-miss route to acquisition or decimation: a missing manifest, credential,
or locked object fails closed. Valid files already in the shared persistent
cache are hash-checked and reused without a download.

Fresh Salad workers intentionally receive no durable R2 credentials. A remote
M8 render therefore stages only the exact already-materialized texture, O7 and
O8 closure beneath the safe untracked `.salad-inputs/` overlay and passes that
root as the recipe's final asset-cache argument. The worker verifies every
R2-locked object's byte size and SHA-256 before Genesis starts; a missing or
changed object fails closed. Delete the transient overlay after the remote job.
Do not add R2 credentials to the worker group or place prepared assets in Git.

The residential PBR development render follows the same boundary with a
separate 128 px derivative pack:

```bash
just render-dispatch render-m8-textured-development \
  artifacts/milestone-8/residential-textures \
  'config/assets/locks/m8-residential-textures-development-v1.json 202 dublin-raised-basement-terrace artifacts/milestone-8/residential-textures' \
  remote 1 3
```

Its lock contains the prepared catalog plus diffuse, roughness, normal and
displacement derivatives for all 19 materials. The render recipe fetches those
objects into the Studio's persistent verified cache before Genesis starts; it
never downloads the upstream 1K Poly Haven sources or resizes textures inside
an ephemeral render worktree.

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

## Transfer and render measurements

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
subsequent worktrees reuse the cache.

The 2026-07-18 O8 reuse proof published the complete current development catalog
as `84` objects totalling `3,445,539` bytes under the tracked
`m8-o8-development-v1.json` lock. The producer directory was moved out of reach,
a fresh cache materialized all 15 families from R2, and an immediate second
materialization emitted zero additional `asset_store.object_fetched` events.
The lock-backed Genesis kinematic review render then succeeded through
`render-dispatch` in `302.53 s` and returned `12,837,907` artifact bytes. This
proves reuse of the exact prepared GLB/USD/texture closure without repeating
decimation. The lock still contains optional van and wheelie-bin local fixtures,
but accepted profiles ignore those families and select the 13 imported CC0
families. The reuse run remains development evidence and does not itself accept
O8 visual or physics quality.
