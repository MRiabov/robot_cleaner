# Evaluation decisions

Numbered decisions owned by the evaluation epic. The entry format is in [the
docs conventions](../docs-conventions.md#decisions).

### 0012. Training truth stores the sensor pose in the job site frame

**Training truth stores `T_site_sensor` as
`exact_site_from_sensor_translation_m` and
`exact_site_from_sensor_quaternion_wxyz`, composed as `T_site_robot ·
T_robot_sensor`.** Quaternions are normalized WXYZ; the spawn's XYZW value is
converted explicitly. The `m9-training-truth-v1` schema revision replaces the
earlier `sensor_from_site` fields without aliases.

Why: the field name then says the direction, and consumers get the sensor
origin in the job site frame without an implicit inverse.

Rejected: storing `T_sensor_site` to keep the old spelling, which gives the job
site origin in the sensor frame and is easy to misuse.

Renumbered 2026-10-30 from the second `0010`.

2026-07-18
