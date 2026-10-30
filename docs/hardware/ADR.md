# Hardware decisions

Numbered decisions owned by the hardware area. The entry format is in [the docs
conventions](../docs-conventions.md#decisions).

### 01. The chassis is wheeled rather than tracked

**Decided:** the machine drives on four wheels with rubber pneumatic or
semi-pneumatic tyres, slowly, as a positioning platform rather than a transit
vehicle. Rough grass and rock are low-speed supported ground only after testing.

**Why:** wheels cost less, are simpler to source and maintain, are more
efficient on paving and tarmac, are easier to clean after a wet job, and fit a
company vehicle.

**Rejected:** a tracked chassis, which is more capable on mud, deep gravel, wet
grass, and uneven garden ground but costs more, is harder to source, maintain,
and clean, and is worse on the hard ground most jobs are worked from.

2026-06-29

### 02. Two front outriggers support mast operation

**Decided:** the baseline support for mast operation is two front outriggers
deployed symmetrically forward and outward at roughly `30` to `45` degrees from
the forward axis, with the rear wheels held by a validated drive hold. Wider or
four-leg support is added only when a measurement shows the two-leg envelope is
insufficient.

**Why:** they carry the forward support that resists the mast's overturning
moment at less cost, complexity, and deployment space than four legs, and most
cleaning happens in front of the base.

**Rejected:** four outriggers as the baseline, which adds cost, mechanism, and
deployment clearance before any measurement justifies it.

2026-06-29

### 03. The lead screw sets mast elevation, not extension

**Decided:** the elevation axis is a linear actuator or lead-screw guidance
linkage near the rotating base that changes mast pitch. Reach comes from a
separate telescopic mechanism.

**Why:** the two axes answer different questions and need different mechanisms;
a pitch linkage is short-stroke and load-bearing, while extension needs several
metres of travel.

**Rejected:** using the lead screw as the extension drive, which the earlier CAD
draft implies and which cannot supply the stroke, stiffness, or collapse
protection that `6.5 m` of reach needs.

2026-06-29

### 04. Extension is chosen on the whole machine, not on mast mass

**Decided:** the extension architecture is selected by comparing the four
complete architecture cases in [mechanism](mechanism.md#the-mast-decision) on
complete-system mass, moving-stage mass, the centre-of-mass curve over
extension, stiffness, backlash, speed, controllability, behaviour on power loss,
collapse prevention, water ingress, fatigue, field repair, supplier risk, and
cost.

**Why:** a competing architecture can move a compressor, winch, motor, or
locking hardware into the chassis, so a quoted mast mass does not describe what
the machine carries or where it carries it.

**Rejected:** choosing on quoted mast mass, which would favour the unpowered
mast for a reason that does not survive the complete machine.

2026-06-29

### 05. The baseline cleaning head is brush and rinse only

**Decided:** the head carries a brush, rinse jets, and passive compliance, and
cleans with purified water. It has no squeegee and no pad.

**Why:** it reproduces proven water-fed practice and keeps one tool in contact
with the glass, which is the motion the mast is built to hold.

**Rejected:** adding a squeegee or pad to the baseline pass, which adds a second
tool, a change-over, and a second contact problem without a measured quality
advantage.

2026-06-29

### 06. Mast-tip thrust is not part of the baseline machine

**Decided:** no product configuration depends on a thrust unit at the mast tip.
The commercial envelope stays stable with thrust disabled. A thrust-assisted
envelope is investigated only if the support polygon keeps a positive failure
margin long enough for a validated stop and retraction after sudden thrust loss.

**Why:** the tip mass, projected area, vibration, power, response, and failure
behaviour may erase the benefit, and active thrust must never be the only thing
preventing an unrecoverable tip.

**Rejected:** treating thrust assist as a stability source, which cannot be
justified until the complete installed machine is measured against passive
alternatives.

2026-06-29

## Open questions

- Do two front outriggers give enough lateral support for a `6.5 m` mast in
  street-channelled wind
  ([02](#02-two-front-outriggers-support-mast-operation))? If not, rear support
  or a constrained mast yaw enters the baseline.
- The extension architecture is still open between pneumatic, internal cable, a
  manual carbon mast, and a hybrid
  ([04](#04-extension-is-chosen-on-the-whole-machine-not-on-mast-mass)). Does P0
  need it settled, or does the simulated mast stand in until a bench prototype?
- The packaging study reaches `21.8 kg` dry against the sub-`10 kg` requirement
  (`PHY-001`). Does the requirement move, or the design?
- Is self-righting in P0 or P1 scope at all, or is it a P2 recovery capability
  the simulation only has to leave room for?
