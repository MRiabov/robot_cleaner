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

### 02. The evaluator reads oracle truth; the policy reads the estimated map

**Decided:** an evaluation applies the same predicate implementation as the
policy to a different pane surface. The evaluator reads the compiled scene and
the true pane surface from
[oracle truth](../glossary.md#oracle-truth), plus the recorded carrier pose. The
policy reads only what its sensors can derive: the estimated map, the estimated
pane surface, and its own pose. The predicate, its thresholds, and the brush
geometry are shared; the pane surface is not, and the evaluator never reads the
policy's estimated map as truth. A unit evaluation first runs on clean oracle
truth to isolate the capability, then on realistic noisy input once the clean
case passes.

**Why:** there is one definition of a credited stroke and two readers with
different information. The policy has to decide from what it can see; the
evaluator has to know what actually happened. Sharing the predicate keeps the
definition from drifting. Separating the pane surface keeps the evaluation from
inheriting the policy's perception error. The staged run separates a capability
failure from a perception failure, which one mixed run cannot. This is the
document-analysis arrangement: the evaluator holds the true document, the policy
holds the OCR text or the flat image.

**Rejected:** two predicate implementations, which drift and turn the evaluation
into a second opinion rather than a measurement; giving the evaluator the
policy's estimated map, which makes the measurement a copy of the claim; running
only on noisy data, which cannot say whether a failure was the capability or the
perception.

2026-11-02

## Open questions

- [01](#01-training-truth-stores-the-sensor-pose-in-the-job-site-frame) puts the
  sensor pose in the training pair. Is the separation from the policy enforced
  by the reader's type alone, or also by the store each reader may open?
