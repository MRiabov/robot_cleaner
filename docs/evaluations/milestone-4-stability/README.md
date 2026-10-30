# Milestone 4 Stability Review Evidence

These checked-in artifacts are deterministic P0 evaluation evidence, not a
production operator UI or physical-stability certification.

Regenerate the bundle from the versioned feasibility parameters and fixed-seed
scenario manifest:

```bash
uv run --locked python scripts/robot/render_stability_review.py
```

The bundle contains:

- `nominal-safe.png`: a `SAFE_TO_CLEAN` snapshot.
- `unsafe-wind.png`: a negative-margin wind rejection.
- `stale-insufficient-support.png`: a stale/insufficient-support rejection.
- `margin-vs-extension.png`: the nominal-scenario margin curve and reject
  threshold.
- `scenario-summary.csv` and `scenario-summary.json`: machine-readable source
  results.

Every scenario records a fixed seed, mast case, extension/yaw/elevation, tank
fill, slope, support loads, wind profile, parameter revision, decision, margin,
and reason code. The top-down PNGs depict the scenario support polygon and
contact points, projected centre of mass, wind vector, limiting edge/margin,
pose panel, and decision badge.
