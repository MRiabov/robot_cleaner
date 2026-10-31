# Street base testing

The end-to-end and integration tests for the street base. Unit tests live beside
the code.

## E2E

### The street reaches the entrance over public ground (`ENV-002`)

#### Setup

A fixed seed with a no-drive topology.

#### Exercise

Generate the scene and export its OpenUSD stage through
`tests/environment_generation/test_street_base_stage.py`.

#### Verify

The exported OpenUSD stage contains the road, footpath, kerb, verge, entrance
path, and foundation with their stable semantic ids, and the entrance path meets
the footpath at the recorded anchor.

#### Fail

A missing footpath, a footpath that stops short of the entrance, or an entrance
path that starts inside the lot fails the check.

### The street stays native terrain plus members

#### Setup

The same scene, with the height map recorded in its manifest.

#### Exercise

Export the OpenUSD stage and resolve its canonical inventory.

#### Verify

The exported OpenUSD stage keeps the terrain native and adds no second ground
body; the street members reference their regions on that one map.

#### Fail

A ground plane or a second terrain prim fails the check.

## Integration

### A drive splits the kerb without splitting access

#### Setup

A topology with `drive_variant = SINGLE`.

#### Exercise

Compile the scene through `ResidentialSceneGenerator`.

#### Verify

The kerb exists on both sides of the crossing, the crossing width matches the
drive, and a route from the street to the entrance stays connected.

#### Fail

A kerb passing through the crossing, or two overlapping kerb members, fails the
check.

### A missing required access member is refused

#### Setup

A valid scene.

#### Exercise

Remove the public footpath while the topology still requires access.

#### Verify

Export refuses the scene and names the missing member.

#### Fail

A scene that exports without access but reports itself valid fails the check.
