# Tralee Residential Street References

This is background: a research checklist, not a requirement. The
requirement derived from it is in the owning scene feature's
`requirements.md`, and a term it uses is defined in
[the glossary](../../../../../glossary.md).

## Purpose And Use

These screenshots are qualitative references for the external street and
neighbourhood context around residential job sites. The project owner
identified all 10 as Tralee examples. They expand the earlier
[Tralee frontage references](../tralee-residential-frontages/README.md) from
individual property owner lots to estate-road topology, neighbouring lots,
public greens, vegetation, utilities and distant landscape context.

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

The set establishes a distinct but composable suburban street family:

- Streets are predominantly unmarked local estate roads, including long
  straights, curves, enclosed ends and branches around shared greens.
- Public open space is a major organizing feature: greens may run beside the
  road, terminate views or separate houses from a rural/landscape edge.
- Footpaths and grass buffers vary independently. Some houses meet a continuous
  footpath; others sit behind broad lawns, narrow verges or open drive aprons.
- Housing includes linked estate rows, detached two-storey houses and bungalow
  streets, with repeated forms varied by colour, porch, drive and property wall.
- Job site edge treatment ranges from open front lawns to low walls, hedges,
  gates
  and dense mature planting.
- Parking is mostly driveway or informal road-edge parking, with vehicles
  sometimes partly on grass or footpath transitions.
- Streetlights, utility lines, young trees and clipped mature street trees
  provide recurring but non-uniform street furniture and vertical structure.
- Hills, mountains, mature tree lines and open land can form the bounded distant
  context instead of an urban building wall.

These are dimensions of the scene set, not claims about how common each
configuration is in Tralee.

## Reference 1: Broad Estate Street With Open Verges

![Tralee street reference 1](./tralee-street-01.webp)

Observed checklist:

- [x] Broad unmarked estate road with a long straight view and sparse traffic.
- [x] Two-storey linked or closely spaced homes sit behind low walls, lawns and
  drive aprons.
- [x] Grass verges and open corner areas widen the public realm.
- [x] Streetlights, hedges and scattered trees repeat at low density.

## Reference 2: Enclosed Estate Court

![Tralee street reference 2](./tralee-street-02.webp)

Observed checklist:

- [x] Short residential branch terminates at a continuous row of houses.
- [x] Shallow lawns and low walls separate front doors from the road.
- [x] Cars occupy drives, road edges and grass-adjacent positions.
- [x] Repeated attached forms vary through front-elevation colour and entrance
treatment.

## Reference 3: Housing Beside A Large Green

![Tralee street reference 3](./tralee-street-03.webp)

Observed checklist:

- [x] Detached or semi-detached houses line one side of a straight local road.
- [x] A large continuous green with young trees occupies the opposite side.
- [x] Narrow house-side footpath and drive crossings contrast with the open
  green edge.
- [x] A portable play item demonstrates temporary resident clutter near the
  public/private job site edge.

## Reference 4: Residential Edge Beside Open Land

![Tralee street reference 4](./tralee-street-04.webp)

Observed checklist:

- [x] Repeating two-storey houses with varied colours and planted frontages.
- [x] A broad grass strip and rough stone wall separate the road from open
  land.
- [x] Footpath and streetlight infrastructure are concentrated on the housing
  side.
- [x] The distant view remains open rather than terminating in more houses.

## Reference 5: Bungalow Street With Distant Hills

![Tralee street reference 5](./tralee-street-05.webp)

Observed checklist:

- [x] Detached bungalows line a narrow unmarked residential road.
- [x] Low walls, gates, hedges and mixed grass/paved frontages vary by lot.
- [x] A parked vehicle partly occupies a grass or verge-side position.
- [x] Hills or mountains remain visible beyond the street and contribute to
  scene depth.

## Reference 6: Open-Plan Bungalow Estate

![Tralee street reference 6](./tralee-street-06.webp)

Observed checklist:

- [x] Bungalows sit behind broad lawns with few hard property walls.
- [x] Continuous footpaths and drive crossings run through open grass frontage.
- [x] Streetlights and small ornamental trees punctuate the road at irregular
  intervals.
- [x] Distant vegetation and hills close the otherwise open corridor.

## Reference 7: Curving Street Around A Shared Green

![Tralee street reference 7](./tralee-street-07.webp)

Observed checklist:

- [x] A local road curves around a broad public green.
- [x] Detached two-storey houses occupy the outside edge behind low walls and
  drives.
- [x] Sparse young trees and mature background vegetation vary canopy scale.
- [x] The curve changes long-range visibility and breaks a simple straight-road
  backdrop.

## Reference 8: Narrow Tree-And-Hedge Corridor

![Tralee street reference 8](./tralee-street-08.webp)

Observed checklist:

- [x] Narrow unmarked road is enclosed by low walls, hedges and regularly spaced
  clipped trees.
- [x] Grass/tree strips and footpaths vary between the two sides.
- [x] A streetlight stands close to private job site edge vegetation.
- [x] Gates, drives and parked vehicles appear intermittently through the
  enclosure.

## Reference 9: Traffic-Calmed Detached-House Street

![Tralee street reference 9](./tralee-street-09.webp)

Observed checklist:

- [x] Detached and semi-detached two-storey houses line a straight local road.
- [x] A raised speed-control feature spans the carriageway.
- [x] Low rendered walls, clipped hedges, drives and continuous footpaths define
  shallow setbacks.
- [x] A road-edge vehicle and varied front-elevation/roof forms disrupt the
  repeated row.

## Reference 10: Mature Avenue Beside A Shared Green

![Tralee street reference 10](./tralee-street-10.webp)

Observed checklist:

- [x] Mature trees form an avenue between a public green and detached houses.
- [x] Houses vary in porch, garage, wall, drive and parking treatment.
- [x] The unmarked road curves gently along the edge of the green.
- [x] Tree trunks and parked vehicles create alternating near-field occluders at
  robot-camera height.

## Required Scene Consequences

- [ ] Street topology supports straight, curved, terminal and branching estate
  roads organized around shared greens or open landscape edges.
- [ ] Footpaths, grass verges, tree strips, broad open lawns, drive crossings
  and carriageways compose independently rather than inheriting one uniform
  cross-section.
- [ ] Neighbourhood housing supports linked rows, detached two-storey houses and
  bungalow streets with per-lot variation in setbacks, walls, hedges, gates,
  drives and frontage planting.
- [ ] Public greens and open-land edges retain explicit public/non-customer
  ownership, bounded geometry and coherent road/footpath relationships.
- [ ] Street assets include driveway and road-edge vehicles, speed-control
  features, streetlights, utility infrastructure, young and mature street trees
  and temporary resident clutter with stable semantic identities.
- [ ] Bounded distant context can represent tree lines, hills or other reviewed
  landscape context without turning it into collidable work-site geometry or
  task authority.
- [ ] Actual simulator backend street, overview, robot-height and
      semantic/collision views distinguish the property owner's lot, public
      road/green, neighbouring properties and visual-only distant context.
- [ ] Representative Tralee neighbourhood regression scenes link these observed
      axes to compiled capabilities, tests and independently reviewed actual-3D
      artifacts; the source screenshots themselves are not acceptance records.

## Read next

- [The typology sets](../README.md)
- [Street base](../../../features/street-base/README.md)
- [Terrain](../../../features/terrain/README.md)
