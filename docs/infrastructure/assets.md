# Assets

Large source packages and reviewed, decimated scene assets live in a private
Cloudflare R2 store instead of Git. Git owns the lock manifest, the store holds
content-addressed objects, and an ignored `data/` directory is a local checkout.

The reason is size and reuse: an imported asset family is tens of megabytes of
GLB, texture, and OpenUSD derivatives, it is shared across worktrees, and it
must not be prepared again for every checkout. The decision is
[infrastructure ADR 03](ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store).

## The rule

- **Nothing fetches implicitly.** Runtime code, ordinary tests, and CI never
  read the store; a run that needs a family fetches its lock first, or uses a
  invocation whose first phase does.
- **A missing blob is a refusal.** A missing manifest, credential, or locked
  blob stops the run with a reason. There is no cache-miss route to acquisition,
  preparation, or decimation.
- **Git holds the manifest, never the bytes.** A prepared directory, a cache, a
  review attempt, a rejected detail level, a catalogue mirror, a signed
  URL, and a credential are all things the store must not carry and Git must not
  carry either.

## Credentials and configuration

The primary checkout's ignored `.env.r2` holds the only credential, at mode
`0600`: `CLOUDFLARE_S3_API_ENDPOINT`, `CLOUDFLARE_R2_ACCESS_KEY_ID`, and
`CLOUDFLARE_SECRET_ACCESS_KEY`. Feature worktrees find that file through Git's
common directory. The credential never enters a commit, a source archive, or a
invocation argument.

The bucket and the blob prefix are not secret and are tracked in
`config/assets/r2-development-v1.json`. Each asset invocation appends structured
records to `artifacts/development/asset-store/application.jsonl`.

## Lock manifests

A lock is a tracked JSON file naming each blob by path, bytes, and SHA-256,
plus the family's licence and source. The store path is
`v1/sha256/<first-two-hex>/<sha256>`, so two families that share a texture store
it once.

Three locks exist: the imported catalog, the residential texture derivatives,
and the vegetation catalog. A lock is written only after every blob upload and
metadata check succeeds, and it is reviewed and committed on the branch that
owns the family.

## Invocations

Every subcommand runs as:

```bash
uv run --locked --extra sim --extra render \
  python scripts/assets/asset_store.py <subcommand>
```

| Subcommand | Does |
| --- | --- |
| `publish-tree` | publish one prepared directory and write its lock |
| `publish-o8-catalog` | publish a complete imported catalog with portable paths |
| `verify` | check that every locked blob exists with matching metadata, without downloading |
| `fetch` | fetch and hash-check a lock into the shared ignored cache |
| `fetch <lock> <directory>` | fetch a lock into an explicit ignored directory |

Publishing sorts regular files, refuses a symbolic link and a licence outside
the allowed set, hashes every file, reuses a blob whose bytes already exist, and
writes the lock last.

Fetching installs nothing until the download matches its byte size and SHA-256:
a partial file is written beside the target and renamed on success. A valid
cached file is reused.

## Preparation

A family is prepared once, by one of four scripts under `scripts/assets/`, each
of which acquires the selected sources, decimates, and writes the prepared
directory that a lock then describes:

- `prepare_imported_asset_catalog.py` for the imported catalog;
- `prepare_polyhaven_catalog.py` for a Poly Haven family;
- `prepare_residential_textures.py` for the residential material derivatives;
- `prepare_vegetation_catalog.py` for the vegetation catalog.

A family that a scene render can use through its published lock needs no
separate render invocation. The two `render_distributed_*` scripts render a
published catalog for a one-off check and duplicate what a scene render already
does; they are not part of this contract and are recorded for removal in
[the infrastructure todo](../infrastructure/todo.md).

## Licence and where it came from

Only a reviewed family enters the store. A Poly Haven or an individually
verified CC0 BlendKit asset keeps the id of the catalogue it came from, its
source URI and revision, its licence, the hash of the source, and the revision
of the preparation that derived the output. These fields travel in the lock and
in the owning catalog entry.

Storing an asset does not create redistribution rights. A marketplace asset
whose licence does not allow redistribution stays out, however convenient it is.

## Retention

A content-addressed blob is durable. The 24-hour worktree cleanup rule applies
to remote Git worktrees, not to accepted blobs. An unreferenced blob is
removed only after a separate reachability audit of every lock and an explicit
owner-approved deletion.

## Measurements

A `2026-07-18` probe fetched seven prepared files totalling `18,189,675` bytes
in `10.18 s`, and the same lock against a warm cache took `1.30 s`, a reduction
of `87.2%`. A four-way parallel fetch took `10.62 s`, so concurrency was removed
because it did not shorten elapsed time. The first complete imported catalog
published `84` objects totalling `3,445,539` bytes; a fresh cache rebuilt all
`15` families from the lock, and an immediate second rebuild fetched nothing.
