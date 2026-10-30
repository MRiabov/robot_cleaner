# Glazing decisions

Numbered decisions owned by the glazing feature. The entry format is in [the
docs conventions](../../../../docs-conventions.md#decisions).

### 01. An open section replaces its pane under one id

**Decided:** an open casement, awning, or sash is the same pane id rotated or
translated, with its moving frame and hardware following it. The compiler
refuses an assembly that keeps a closed pane underneath an open section.

**Why:** two panels for one pane double-count the glass, hide the opening, and
make a later perception result ambiguous about which pane it saw.

**Rejected:** drawing an open panel in front of intact glazing so the aperture
looks occupied.

2026-10-30

### 02. A bar between the glass sheets is visual-only

**Decided:** a decorative bar is physical only when it projects past the outer
glass. Bars between the sheets and printed grids are visual-only members
parented to the pane, and they never split a pane surface or add an obstacle.

**Why:** the brush crosses an internal bar and cannot cross an applied one, and
a review render cannot tell them apart without the recorded distinction.

**Rejected:** treating every visible bar as an obstacle, which invents cleaning
regions too narrow for the head.

2026-10-30

### 03. An assembly with an open section leaves the target set

**Decided:** a window containing an open section is labelled `do-not-clean` and
is removed from the cleaning target set, while its panes keep their identity as
scene objects.

**Why:** a partly open casement changes the cleanable plane and is an
obstruction, so a target there would ask the robot to clean something it cannot
reach safely.

**Rejected:** keeping the fixed panes of that window as targets, which makes one
window's job specification depend on a moving part beside it.

2026-10-30

## Open questions

- [03](#03-an-assembly-with-an-open-section-leaves-the-target-set) removes a
  whole window, including its closed panes, from the job. Is that the outcome a
  technician expects, or should each closed pane stay a target on its own?
