# Openings decisions

Numbered decisions owned by the openings feature. The entry format is in [the
docs conventions](../../../../docs-conventions.md#decisions).

### 01. Window cells come from positive weights, not an equal grid

**Decided:** a rectangular window partitions its clear opening by positive row
and column weights, and the members are placed from those weights. The reviewed
Irish families are recorded as weight sets, including a `68/32` full-height
split, rather than as separate hard-coded window types.

**Why:** ordinary Irish windows are visibly unequal, an equal grid is a
recognisable wrong answer, and one weight rule covers new proportions without a
new code path.

**Rejected:** an enum of complete rectangular window templates, which grows with
every observed frontage and still cannot express a new proportion.

2026-10-30

### 02. A door opening panel is assembled, never glazing over a slab

**Decided:** a door opening panel is a set of non-overlapping solid and glazed
parts. The compiler refuses a profile whose solid parts overlap its glazing in
the panel plane.

**Why:** an opaque timber slab behind decorative glazing is invisible in a front
view and obvious through the glass, and a cleaning-head camera looks through the
glass at close range.

**Rejected:** placing glass in front of a solid panel and calling the result a
glazed door.

2026-10-30

### 03. Pane soiling is evaluator truth, never policy input

**Decided:** generated soiling records its seed, class, severity, pane-local
regions, expected extra passes, and scrub intent. Those fields are kept out of
any policy observation, and a region is capped at `25 %` of the pane.

**Why:** a policy that can read the answer cannot be measured, and an unbounded
region would authorise a cleaning pass the mounted executor cannot perform.

**Rejected:** exposing severity or expected treatment as a policy-visible field
so that a rule-based baseline could be tuned against it.

2026-10-30

## Open questions

- [03](#03-pane-soiling-is-evaluator-truth-never-policy-input) fixes the soiling
  cap at `25 %` inside the scene. Is the cap a scene decision or a cleaning
  request decision, and should it move to the cleaning feature?
