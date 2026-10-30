# Hardware definition requirements

## Outcome

## Requirements

The reference mast section, `m3-r3e-reduced-beam-v1`, used by
[hardware-definition ADR 03](ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam):

| Quantity | Value |
| --- | --- |
| Tubes | five pultruded carbon tubes, 1.5 m each |
| Outside diameters | 50, 44, 38, 32, 26 mm |
| Wall | 1.0 mm |
| Effective bending modulus | 125 GPa |
| Density | 1550 kg/m³ |
| Extension | each tube starts 1.25 m beyond the previous, 0.25 m overlap, 6.5 m reach |
| Mass | tubes 1.351 kg, scaled to the 1.5 kg reference mast, plus a 0.5 kg rigid head |

These values lie inside published pultruded-tube ranges
([Exel tube guide](https://exelcomposites.com/wp-content/uploads/2024/11/Exel-Composites-Tubes.pdf)).
They are not a supplier or laminate selection. The 5 kg powered cable-mast case
uses a separately versioned 2.0 mm wall section with distributed cable and drive
mass, never this unpowered reference relabelled.

The mast load envelope:

| Limit | Value |
| --- | --- |
| Reference lateral tip load | 5 N |
| Maximum validated lateral load | 10 N |
| Maximum head displacement | 0.35 m |
| Maximum reduced curvature | 0.08 rad/m |
| Recovery after five seconds | within 0.010 m, residual head speed below 0.010 m/s |

Invalid input, a load above the envelope, excess deformation, a non-finite
value, or no recovery raises a named fault. These are simulation acceptance
limits, not physical safe working loads.

## Acceptance

## Out of scope
