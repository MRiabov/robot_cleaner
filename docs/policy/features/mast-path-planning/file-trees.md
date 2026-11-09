# Mast path planning file trees

## Owned

- `src/robot_cleaner/policy/features/mast_path_planning/models.py`: the request,
  the node, the path, the decision, and the refusal.
- `src/robot_cleaner/policy/features/mast_path_planning/search.py`: the
  configuration grid, the lazy collision check, and the cost.
- `src/robot_cleaner/policy/features/mast_path_planning/planner.py`:
  `MastPathPlanner`, which turns a request into a path or a refusal.
- `src/robot_cleaner/policy/features/mast_path_planning/geometry.py`: the
  exact clearance between one body and one volume.
- `src/robot_cleaner/policy/features/mast_path_planning/body_source.py`:
  `MastKinematicsBodySource`, which dresses the measured mast as the boxes the
  search measures.
- `src/robot_cleaner/policy/features/mast_path_planning/__init__.py`: the
  published names.
- `tests/general/policy/features/mast_path_planning/`: the simulator-neutral
  search and refusal tests.
- `tests/mujoco/policy/features/mast_path_planning/`: the seed `801` approach,
  the blocked goal, and the retreat.

## Documents

| Document | Holds |
| --- | --- |
| `README.md` | what the feature is, what it consumes, and what it owns |
| `requirements.md` | the outcome, the numbered requirements, and the acceptance |
| `data-models.md` | the request, the path, the decision, the refusal, and the invariants |
| `ADR.md` | the map, the one volume set, the search, the retreat, and the re-plan |
| `testing.md` | the end-to-end and integration cases |
| `file-trees.md` | this file |

## Shared

- `src/robot_cleaner/runtime/features/mast_guardrail/models.py` owns
  `MastGuardrailKeepOutVolumeSet`, `MastGuardrailKeepOutVolume`, and the
  clearance each volume carries. This feature reads them and never defines one.
- `src/robot_cleaner/simulation/hardware_definition/kinematics.py` owns
  `MastKinematics`, including the batched forward kinematics, the solve the
  planner samples, and the `bodies` geometry the source reads.
- `src/robot_cleaner/simulation/hardware_definition/mast_bodies.py` owns the
  mast's body geometry and `mast_bodies`, which places the boom, the
  telescopes, the rigid head, and the tip envelope at a layer of poses. The
  mast guardrail's own body models read the same placement later.
- `src/robot_cleaner/policy/features/cleaning/window/executor.py` asks for the
  approach and the retreat and executes the returned sequence. It keeps the
  wall-return witness and the stroke plan.
- The map adapter owns the conversion from the estimated map to the volume set.
  Where that map comes from off the simulator is the open item in the runtime
  todo.

## Generated

None. The plan view draws a path; it is run output.
