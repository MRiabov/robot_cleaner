# Dublin Residential Street References

This is background: a research checklist, not a requirement. The
requirement derived from it is in the owning scene feature's
`requirements.md`, and a term it uses is defined in
[the glossary](../../../../../glossary.md).

## Purpose And Use

These screenshots are qualitative references for the external street and
neighbourhood context around residential job sites. The project owner
identified all 10 as Dublin examples. They expand the earlier
[Dublin frontage references](../dublin-residential-frontages/README.md) from
individual property owner lots to the public road corridor, neighbouring lots,
street vegetation, utilities, parking and distant context that a robot and its
cameras would encounter.

Use the set to derive procedural scene grammar, fixed neighbourhood regression
cases and visual-review criteria. It is not a dimensional survey, camera
calibration, traffic-engineering specification, property-boundary survey or
proof that any visible public or neighbouring space is available to the robot.
Lengths, widths, slopes, clearances and ownership cannot be recovered reliably
from these views and must not be copied as measurements.

The screenshots may be subject to Google imagery terms and third-party rights.
Keep them as internal engineering research references. Do not treat them as
redistributable visual assets, production textures or a cleared model-training
dataset without a separate licensing review. Precise addresses are
intentionally not transcribed or inferred; some source UI and street labels
remain visible in the supplied pixels.

The persisted files are WebP recompressions of the supplied PNGs at their
original pixel dimensions. Dimensions, source filename mapping, and SHA-256
hashes of the committed files are recorded in [manifest.csv](./manifest.csv).

Checklist semantics used below:

- `[x]` means the feature is visibly present in the supplied screenshot; it
  does not establish its dimensions, prevalence, hidden geometry or legal use.
- `[ ]` under required scene consequences is a neighbourhood obligation. Check
  it only when neutral scene grammar, the assembled simulator backend scene,
  repeatable tests and an actual 3D review prove the behavior.

## Cross-Scene Findings

The set requires more than repeating one road plane behind a property owner's
house:

- Street hierarchy ranges from narrow unmarked local estate roads to a marked
  distributor/bus corridor, dense inner-urban street and waterfront edge.
- Road sections vary in width, centre/edge markings, coloured side lanes,
  traffic-calming tables, parking pressure and relationship to the kerb.
- Footpaths may be broad or narrow, continuous or interrupted by drives, and
  separated from traffic by grass verges, tree pits or no buffer at all.
- Public greenery ranges from isolated street trees and narrow verges to a
  continuous open green; mature canopies can dominate the street corridor.
- Lot edges combine zero setbacks, low masonry walls, piers, railings, hedges,
  open drives and shallow front gardens.
- Vehicles appear on the carriageway, in marked or informal edge positions,
  on drives and as large moving context such as a bus.
- Poles, overhead wires, streetlights, signs, drains, bus markings and roadwork
  clutter are ordinary external-context elements rather than exceptional props.
- The active property owner's lot must remain semantically distinct from public
  space, neighbouring lots and distant non-target buildings even when the
  streetscape appears visually continuous.

These are dimensions of the scene set, not claims about how common each
configuration is in Dublin.

## Reference 1: Tree-Lined Local Street With Mixed Verges

![Dublin street reference 1](./dublin-street-01.webp)

Observed checklist:

- [x] Unmarked two-way residential carriageway with a long straight view.
- [x] Footpaths, intermittent grass verges and mature street trees on both
  sides.
- [x] Repeating low walls, brick piers, gates and shallow front gardens.
- [x] Vehicles distributed between the road edge, drives and distant corridor.

## Reference 2: Enclosed Residential Close

![Dublin street reference 2](./dublin-street-02.webp)

Observed checklist:

- [x] Short unmarked local street with a visually enclosed terminal end.
- [x] Broad footpaths interrupted by many drive crossings and small grass/tree
  verges.
- [x] Mature trees create strong vertical landmarks and canopy occlusion.
- [x] Repeated houses vary independently in porch, property wall, drive and
      parking treatment.

## Reference 3: Marked Residential Distributor

![Dublin street reference 3](./dublin-street-03.webp)

Observed checklist:

- [x] Wider marked carriageway with centre markings and coloured side lanes.
- [x] Closely spaced two-storey housing still fronts directly onto the larger
  corridor.
- [x] Vehicles occupy driveways and road edges while trees and utility poles
  repeat along the street.
- [x] Footpath, kerb, side-lane and private-drive transitions form a layered
  cross-section.

## Reference 4: Constrained Bus Corridor

![Dublin street reference 4](./dublin-street-04.webp)

Observed checklist:

- [x] Urban road carrying a bus and other traffic beside residential frontage.
- [x] Road markings, streetlights and narrow footpaths occupy a constrained
  corridor.
- [x] High stone walls, mature trees and parked vehicles create enclosure and
  occlusion.
- [x] Neighbouring house types and job site edge treatments differ across the
      road.

## Reference 5: Stone-Walled Mature Frontage

![Dublin street reference 5](./dublin-street-05.webp)

Observed checklist:

- [x] Large red-brick neighbouring houses behind a continuous stone wall.
- [x] Narrow gates and drive openings interrupt the wall at irregular spacing.
- [x] Mature shrubs and trees obscure lower front elevations and lot interiors.
- [x] The public footpath passes immediately outside the private job site edge.

## Reference 6: Traffic-Calmed Tree-Lined Street

![Dublin street reference 6](./dublin-street-06.webp)

Observed checklist:

- [x] Straight residential street with a contrasting raised or table-like road
  treatment.
- [x] Parked cars, vans and temporary traffic items occupy several corridor
  positions.
- [x] Repeating street trees and lights alternate with hedged or railed
  frontages.
- [x] Footpaths and drive crossings vary along otherwise continuous kerbs.

## Reference 7: Dense Inner-Urban Residential Street

![Dublin street reference 7](./dublin-street-07.webp)

Observed checklist:

- [x] Mixed terraced housing with near-zero or very shallow setbacks.
- [x] Narrow footpaths, on-street vehicles and temporary roadworks constrain the
  corridor.
- [x] Overhead cables, poles and streetlights add layered linear infrastructure.
- [x] Larger distant buildings terminate the view beyond the immediate houses.

## Reference 8: Utility-Lined Local Avenue

![Dublin street reference 8](./dublin-street-08.webp)

Observed checklist:

- [x] Narrow unmarked local carriageway with parked vehicles and no dedicated
  parking lane.
- [x] Repeating low walls and drive openings sit close to narrow footpaths.
- [x] Timber utility poles and overhead wire bundles run through the street
  corridor.
- [x] Street trees, hedges and front-garden planting create intermittent
  occlusion.

## Reference 9: Housing Beside A Public Green

![Dublin street reference 9](./dublin-street-09.webp)

Observed checklist:

- [x] Houses and parked vehicles line one side of an unmarked local street.
- [x] A continuous public green with mature trees occupies the opposite side.
- [x] Footpaths, kerbs, road-edge markings, poles and overhead wires remain
  visible despite the open edge.
- [x] Private walls and gates vary along a visually continuous housing row.

## Reference 10: Residential Waterfront Edge

![Dublin street reference 10](./dublin-street-10.webp)

Observed checklist:

- [x] Detached low-rise houses with deep landscaped setbacks and broad drives.
- [x] A curving road runs beside a stone-walled or raised non-residential edge.
- [x] Utility poles, overhead wires, footpath/kerb transitions and sparse
  parking shape the open corridor.
- [x] Distant edge context differs materially from another row of houses or a
  generic closed backdrop.

## Required Scene Consequences

- [ ] Street topology supports straight and curved local roads, enclosed
  closes, marked distributor corridors and residential edges beside open
  non-residential context.
- [ ] Road cross-sections independently compose carriageway width, markings,
  coloured side lanes, kerbs, traffic calming, footpaths, drive crossings,
  verges and tree pits without collapsing them into one material plane.
- [ ] Neighbourhood placement supports houses on one or both sides, varying lot
  setbacks and lot edges, open greens and bounded distant context while
  preserving coherent exits and occlusion.
- [ ] Street assets include parked context vehicles, poles/wires, streetlights,
  signs, drains, temporary road items and mature/young street vegetation with
  stable semantic identities and reviewed runtime geometry.
- [ ] Parking composes independently on drives and carriageway edges and does
      not silently block every required route or overwrite the active job
      specification.
- [ ] Actual simulator backend street, overview, robot-height and
      semantic/collision views distinguish the property owner's lot, public
      road/footpath, neighbouring properties and visual-only distant context.
- [ ] Public and neighbouring context never expands autonomous authority,
  target ownership, valid base poses or routes merely because it appears open.
- [ ] Representative Dublin neighbourhood regression scenes link these observed
      axes to compiled capabilities, tests and independently reviewed 3D scene
      artifacts; the source screenshots themselves are not acceptance proof.

## Read next

- [The typology sets](../README.md)
- [Street base](../../../features/street-base/README.md)
- [Terrain](../../../features/terrain/README.md)
