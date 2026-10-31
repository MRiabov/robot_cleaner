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

## Open questions

- [01](#01-training-truth-stores-the-sensor-pose-in-the-job-site-frame) puts the
  sensor pose in the training pair. Is the separation from the policy enforced
  by the reader's type alone, or also by the store each reader may open?
