# Scene manual verification

The cases a person runs to accept a generated scene. The software tests are in
each feature's `testing.md` and run in CI; a case here is accepted only when
the owner has seen it and either accepted it or named a correction.

## Cases

One row per scenario the epic's acceptance covers, run by hand. The case names
the outcome it expects, and the scenario is the detail.

| Case | Status |
| --- | --- |
| A random seed builds one scene that looks like a house and its street | Not run |

## Verdict

The case is the pre-proof of
[the review rule](architecture.md#failure-behaviour): a person looks at created
geometry, never at a bound, a plan, or a separate drawing. It is not the
portfolio review the epic closes on, which judges the frozen manifests and binds
each verdict to the digest of the geometry it judged.

The entry point is
`scripts/manual-verification/simulation/scene/view_generated_scene.py`. Each
run draws a seed and a generation profile, generates the scene they describe,
builds the MuJoCo physics description the backend would build for it, and opens
it in a window. `--seed` and `--profile` reopen a scene someone has already
looked at, and `--headless` builds it and writes the summary without a display.

```bash
uv run --locked --extra sim python \
  scripts/manual-verification/simulation/scene/view_generated_scene.py
```

The camera starts over the property owner's lot, so one pass shows the house,
its gardens, and the street and neighbours it stands in. The left button orbits,
the right button pans, and the wheel zooms to whatever part of the scene the
reader wants to inspect.

The window opens with the viewer's panel, which carries the buttons a verdict is
kept with and the toggles a review inspects geometry with. `Tab` shows and hides
it, and `Shift+Tab` adds the right panel, which lists the joints and actuators a
scene alone does not have. The panel's `File` section writes into the directory
the review was started from:

| Button | What it writes |
| --- | --- |
| `Save xml` | `mjmodel.xml`: the compiled scene as MJCF |
| `Save mjb` | `mjmodel.mjb`: the same scene in MuJoCo's binary format |
| `Print model` | `MJMODEL.TXT`: the compiled scene's arrays |
| `Print data` | `MJDATA.TXT`: the simulation data the window is showing |
| `Screenshot` | `screenshot.png`: the window as it stands, panel included |
| `Quit` | the window closes |

`Option` is the section the review inspects with: shadows, reflections, contact
points and forces, the geometry and joint groups, and the help and sensor
overlays.

`C` copies the review's diagnostics to the clipboard. The block names the seed
and the profile, the generator and catalogue revisions, the compiled scene's
counts, where the camera looks, the worktree and commit the code was read from,
and the invocation that reopens the same draw from that worktree. The window
names the draw and the worktree in its own top-left corner while it is open, and
the same block is printed to the terminal, so a session with no clipboard tool
still has it. `Esc` or `Q` also quits.

The window opens through XWayland where the machine runs one, so the desktop
draws a title bar and a close button around it. A Wayland-only session shows it
undecorated, because this GLFW build draws no frame of its own when the libdecor
plugin is missing, and closing is then `File` > `Quit`, `Esc` or `Q`.
`PYGLFW_LIBRARY_VARIANT=wayland` keeps the native Wayland window instead.

Each run draws one profile uniformly from the fixed catalogue and a fresh seed,
so the case judges a scene from a labelled condition family. It does not claim
the generator's whole space: a profile-free sampling rule for training data is
[an open action](todo.md) rather than something this case proves.

The run writes its summary to the `artifacts/` directory beside the entry
point: the seed, the profile, the generator and asset catalogue revisions, and
the compiled scene's counts. The verdict is kept with it, accepted or a
correction that names the seed showing the fault.

## Open questions

- Does the exported OpenUSD stage need its own case, judged in Blender? The
  MuJoCo window shows the scene the simulator consumes and cannot show
  materials, UVs, or the exporter's hierarchy, so a yes adds a case row here
  and a second entry point under `scripts/manual-verification/simulation/scene/`
  that exports one random scene and opens its OpenUSD stage in Blender; it
  would not replace the review the epic closes on.
