# M8 O7 Imported Bushes, Hedge Fences, And Vines

Status: Ready for review
Owner: Maksym Riabov
Branch: `feature/m8-proper-bushes`
Base: `origin/main`

## Observable Outcome

The O7 residential review uses pinned CC0 imported foliage for
recognisable bushes, varied hedge rows, neighbour-dividing hedge fences, hedge
caps on selected low walls, and sparse wall-attached vines. Reachable shrubs and
hedges retain separately inspectable conservative box collision proxies. The
detailed foliage and wall vines are collision-free visual members; the owning
wall remains the collision authority for vines.

## Sources And Budgets

- Yughues' OpenGameArt `Free Hedges` pack, CC0, supplies two dense round bush
  variants, reused at near-natural proportions for overlapping hedge rows. The
  exact `7z` archive is pinned
  by SHA-256; selected OBJ and alpha-texture members are converted to GLB with
  masked, two-sided foliage materials. Bush variants remain below `2,000`
  triangles per module, with `512 px` base colour.
- Poly Haven `shrub_04`, CC0, supplies one flatter vine/branch variant capped at
  `1,200` triangles and a `512 px` base-colour texture.
- Poly Haven source glTF and include closure are pinned by MD5 alongside the
  OGA archive pin in `m8-o7-imported-vegetation-v2.json`. Prepared GLB, derived
  USD layer, texture, source page, source revision, and SHA-256 facts remain in
  the generated catalog and acquisition lock. Catalog loading rebases prepared
  members beneath the supplied catalog root when the catalog moves between
  isolated worktrees, then verifies the same recorded hashes.
- Each hedge uses up to six authored crowns as two staggered, strongly
  overlapping rows. This produces one continuous clipped foliage volume from
  both garden sides while staying within the
  [imported-assets ADR 01](../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2)
  `8,000`-triangle vegetation ceiling.
- Standalone bushes use three slightly offset authored crowns so the alpha
  cutout surface remains leafy without exposing the wall or terrain behind it
  as an apparent internal block.
- Shaded review aggregates collision-free, irregular lobed foliage cores per
  hedge or shrub beneath
  the imported leaf shell. This makes bushes and clipped hedges continuous
  without exposing rectangular proxy faces; the conservative box remains
  visible only in the collision pass.
- Shaded Genesis review binds the prepared PNG's RGB and alpha channels as
  explicit Genesis diffuse and hard-masked opacity textures on a two-sided
  surface. The runtime mask admits only alpha values `>= 254`, preventing
  resized edge-bleed RGB from appearing as source cards. Flat procedural review
  colours and implicit GLB alpha handling are not allowed to replace it.

## Collision Claim Boundary

Each reachable shrub or hedge exports its neutral bounds as one oriented box
with `STATIC_COLLIDABLE` role. Imported foliage instances are
`KINEMATIC_VISUAL` and contribute no collision geometry. This is an appropriate
coarse vegetation obstacle for P0 route/contact semantics; the current rigid
environment adapter does not model branch bending or a botanical elastic
material. Screenshots and visual-only renders therefore mark collision contact,
deformation, elastic response, dynamics, navigation, and policy behavior as
`NOT_EVALUATED`.

## Acceptance Scenarios

### Imported shrubs remain separate from collision authority

- Given a generated scene with reachable shrubs and hedges;
- when its imported O7 catalog is composed into OpenUSD;
- then every foliage instance references a pinned prepared GLB as
  `KINEMATIC_VISUAL`, while the owning semantic shrub/hedge remains one
  conservative collidable box.

### Hedge fences divide the active and neighbouring gardens

- Given the east customer/neighbour boundary wall;
- when O7 vegetation is compiled;
- then two grounded, protected hedge runs follow the wall without replacing the
  wall or blocking the deliberate gap between runs.
- and the frontage side hedge is relocated onto that neighbour boundary rather
  than closing the customer's route into the backyard;
- and at least `1.8 m` of the side-passage width remains clear of all hedge
  proxies, including beside the passage protrusion.

### Low-wall boundary receives a hedge cap

- Given an eligible low wall;
- when O7 vegetation is compiled;
- then the hedge cap is attached to the wall top rather than incorrectly
  regrounded to terrain.

### Missing or modified imported catalog fails closed

- Given a missing catalog, modified prepared GLB, modified USD layer, or invalid
  source/license fact;
- when imported O7 export begins;
- then export fails before Genesis materialization with a stable
  `O7_IMPORTED_VEGETATION_*` or `O7_VEGETATION_CATALOG_*` reason.

## Reproduction

```bash
just prepare-m8-o7-vegetation-catalog
just render-dispatch render-m8-o7-vegetation \
  artifacts/milestone-8/o7-vegetation \
  'artifacts/milestone-8/o7-imported-vegetation-catalog artifacts/milestone-8/o7-vegetation skip' \
  remote
```

The dispatcher transfers the non-ignored prepared catalog with the isolated
source overlay, performs the Genesis render in the cloud worktree, and retrieves
the requested review directory.

The render is a fast kinematic visual review. Focused general tests validate the
neutral placement, catalog closure, stage composition, box proxies, and visual
roles. A dedicated rigid contact/deformation scenario remains deferred because
this task does not introduce detailed vegetation dynamics.

## Scope Boundary

This task improves O7 scene assets and boundary composition. It does not accept
O7, qualify collision/contact behavior, change M8's independent-review gate, or
claim model-backed policy qualification.
