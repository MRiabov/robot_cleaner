# Evaluation decisions

Numbered decisions owned by the evaluation epic. The entry format is in [the
docs conventions](../docs-conventions.md#decisions).

### 01. Training truth stores the sensor pose in the job site frame

**Decided:** training truth stores `T_site_sensor` as the pair
`exact_site_from_sensor_translation_m` and
`exact_site_from_sensor_quaternion_wxyz`, composed from the job site frame
through the robot frame to the sensor frame as
`T_site_robot · T_robot_sensor`. Quaternions are unit-length WXYZ, and the
validated spawn transform, which stores XYZW, is converted once, explicitly. The
`m9-training-truth-v1` schema revision replaces the earlier `sensor_from_site`
fields without aliases.

**Why:** the field name then says which way the transform points, and consumers
get the sensor origin in the job site frame without an implicit inverse.

**Rejected:** storing `T_sensor_site` to keep the old spelling, which gives the
job site origin in the sensor frame and is easy to misuse.

2026-07-18

### 02. One predicate, two adapters: oracle truth and the estimated map

**Decided:** the predicate and its typed input are shared; the adapters that
produce that input are not. The evaluator adapts the compiled scene and the true
pane surface from
[oracle truth](../glossary.md#oracle-truth) plus the recorded carrier pose. The
policy adapts the estimated map, the estimated pane surface, and its own pose.
The typed input is the same in both cases: the carrier pose, the gap, the stroke
and waypoint identity, and the pane surface the gap is measured against. The
evaluator never reads the policy's estimated map as truth. A unit evaluation
first runs on clean oracle truth to isolate the capability, then on realistic
noisy input once the clean case passes.

At P0 the estimator that builds the estimated map does not exist; it is P1
work. The policy's estimated map is therefore the compiled scene passed through
an adapter that stands in for the estimator. Both readers then use the same
geometry, and a P0 evaluation tests the cleaning capability, not the estimator.
P1 replaces the adapter with the estimator, so the policy's estimated map
carries its error and the evaluation tests both.

**Why:** one definition of a credited stroke, two information sources. The
adapters keep the sources apart; the typed input keeps the two measurements
comparable. Sharing the predicate keeps the definition from drifting, while
separate adapters keep the evaluation from inheriting the policy's perception
error. The staged run separates a capability failure from a perception failure,
which one mixed run cannot. This is the document-analysis arrangement: the
evaluator holds the true document, the policy holds the OCR text or the flat
image.

**Rejected:** the evaluator reading the policy's estimated map, which makes the
measurement a copy of the claim; a separate predicate definition per consumer,
which drifts; running only on noisy input, which cannot separate the capability
from the perception.

2026-11-02

## Open questions

- [01](#01-training-truth-stores-the-sensor-pose-in-the-job-site-frame) puts the
  sensor pose in the training pair. Is the separation from the policy enforced
  by the reader's type alone, or also by the store each reader may open?
