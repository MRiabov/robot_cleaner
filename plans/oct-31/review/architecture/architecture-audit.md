# Architecture audit: what the design does not cover

Status (2026-10-31): open. **Scope note:** this audit assumes the system is a
product. The project is a master's thesis; read
[the thesis audit](../thesis/thesis-audit.md) first, and use this file as the future-work
reference for the product areas the thesis does not claim.
[The P2 split](../thesis/thesis-p2-split.md) reclassifies all 97 gaps.

This is the architectural companion to
[the document audit](../README.md). It does not repeat the 70 mechanical bugs or
the 90 decisions in [bugs.md](../bugs.md) and
[open-questions.md](../open-questions.md); it asks a different question: **what
major area of the system has no architecture at all, or only a requirement row
where a design decision is needed?**

The audit base is `b3bb8d85`, with the typology move (`79a3eb59`) applied.
Read-only: nothing under `docs/` or `src/` was changed.

The short answer: the repository has a strong architecture for the parts it has
touched — the simulator contract, the runtime authority chain, the record
readers, the policy loop, and the scene pipeline — and almost no architecture
for the system that makes the product a product: the people, the cloud, the
edge deployment, the data factory, the safety case, and the physical machine's
life. Five of the fifteen domains below have no architecture document at all,
and two more have only prose.

## How to read this

1. The system as designed (`#the-system-as-designed`) reconstructs the context
   and containers the documents actually describe, in one place. There is no
   such view in `docs/` today; that is finding A-1.
2. The coverage chart (`#the-coverage-chart`) scores each domain against six
   views. A red row is a domain with requirements but no architecture; a red
   column is a view that the project applies unevenly.
3. The gap register (`#the-gap-register`) is the ranked list. Each gap names what
   must be decided, what exists, the consequence of leaving it, and the
   document that should own it.
4. The decision backlog (`#the-decision-backlog`) orders the ADRs to write
   first, because several gaps collapse into one decision.
5. What is deliberately deferred (`#what-is-deliberately-deferred`) separates
   the PRD's declared P2 work from the things that are absent without a
   decision. A deferral with a seam is not a gap; a deferral with no seam is.

The per-domain deep dives are the seven `arch-*.md` reports beside this file.

## The system as designed

### Context

```text
                      ┌──────────────────────────────┐
   property owner ───►│  job site: house, access,     │
   (site, water,      │  ground, neighbours, weather  │
    permission)       └──────────────┬───────────────┘
                                     │ physical work
   field technician ────────────────►│
   (local panel, manual control)     │
                              ┌──────▼───────┐
                              │    ROBOT     │
                              │  edge + HW   │
                              └──┬────────┬──┘
                                 │        │ telemetry / video / commands
        remote supervisor ───────┼────────┼──────────► CLOUD PLATFORM
        (see, pause, approve)    │        │            (identity, jobs,
                                 │        │             telemetry, OTA,
        cleaning company ────────┼────────┼──────────►  evidence, dashboards)
        (fleet, analytics)       │        │
                                 │        │
   development ──────────────────┘        └──────────► asset store / model
   (simulator, evaluator, CI)                          registry / artifacts
```

The documents describe the robot, the simulator, and the evaluator. The cloud
platform, the supervisor console, the company integration, the model registry,
and the update service are names in requirements, not boxes with contracts.

### Containers the documents imply

| Container | Exists in docs? | What it owns | Missing design |
| --- | --- | --- | --- |
| Robot edge runtime | yes, `runtime/` | authority, state machine, safety gate, event log | process model, real-time guarantees, crash recovery, OTA, telemetry |
| Robot hardware | yes, `hardware/` + URDF | drive, mast, water, power, cameras | thermal, IP/EMC, maintenance, manufacturing, BMS detail |
| Local technician panel | one paragraph | manual control, setup | interaction model, permissions, failure display |
| Remote supervisor console | requirement rows only | see, pause, approve | media path, latency budget, authority model, audit trail |
| Cloud platform | explicitly "no platform architecture" | fleet, jobs, telemetry, updates, billing (out of scope) | identity, tenancy, ingestion, storage, retention, APIs |
| Model/prediction service | implied by policy origins | inference, weights, prompts | serving, versioning, fallback, monitoring, cost |
| Data/ML pipeline | `policy/data.md` describes supply | datasets, training, evaluation | collection tooling, labelling, registry, promotion |
| Simulator + scene pipeline | yes, `simulation/` | scene, physics, render | fidelity strategy, sim-to-real calibration |
| Evaluator + evidence store | yes, `evaluation/` | qualification rate, records | retention, audit access, statistical design |
| CI + artifact store | yes, `general-architecture/`, `infrastructure/` | build, test, scenes | release/versioning of the product itself |

### Lifecycle the documents do not model

```text
sell → schedule → transport → deploy → job → intervene → complete → stow
     → charge → maintain → update → retire
```

Only `job` and `intervene` have architecture. `transport`, `deploy`, `stow`,
`charge`, `maintain`, `update`, and `retire` appear as requirements or hardware
prose but not as designed states with transitions, responsibilities, data, and
failure behaviour. A robot is a lifecycle product, not an episode.

## The coverage chart

Legend: **●** designed (a document plus a decision or a check), **◐** named but
not designed (requirement, responsibility, or prose only), **○** absent,
**—** deliberately out of scope in the PRD.

| Domain | Requirements | Architecture / ADR | Contracts | Implementation | Verification | Operations |
| --- | --- | --- | --- | --- | --- | --- |
| Product and business workflow | ● | ○ | ○ | ○ | ○ | ○ |
| Actors and supervision | ● | ○ | ○ | ○ | ○ | ○ |
| Fleet and cloud platform | ● P2 | ○ | ○ | ○ | ○ | ○ |
| Edge deployment and lifecycle | ◐ | ◐ | ○ | ○ | ○ | ○ |
| Runtime and safety control | ● | ● | ● | ● | ◐ | ○ |
| Perception and state estimation | ● | ◐ | ◐ | ○ | ○ | ○ |
| Planning and motion control | ● | ◐ | ◐ | ◐ | ◐ | ○ |
| Policy and model-backed decision | ● | ● | ● | ◐ | ○ | ○ |
| Data platform and MLOps | ◐ | ◐ | ◐ | ○ | ◐ | ○ |
| Physical machine | ● | ● | ◐ | ◐ | ○ | ○ |
| Simulation and scenes | ● | ● | ● | ● | ◐ | ◐ |
| Evaluation and evidence | ● | ● | ● | ◐ | ◐ | ○ |
| Security, privacy, and legal | ◐ | ○ | ○ | ○ | ○ | ○ |
| Operations and service | ◐ | ○ | ○ | ○ | ○ | ○ |
| Engineering platform and release | ● | ● | ◐ | ● | ● | ◐ |

What the shape says:

- **The bottom row is healthy.** Repository engineering is the one area where
  requirements, decisions, contracts, code, checks, and operations all exist.
- **The robot's inner loop is the next most complete.** Runtime, safety, and the
  simulator are the parts the project has thought hardest about.
- **The product's outer loop is almost blank.** Everything that turns a working
  robot episode into a cleaning service — supervision, fleet, deployment,
  data protection, maintenance, release — is a requirement or a sentence.
- **Verification thins out at the edges.** The more a domain depends on a
  person, a cloud service, or a physical prototype, the less there is to run.

## The gap register

See [the gap register](architecture-gaps.md). It is ordered by what blocks the
most later work, not by how easy it is to fix.

## The decision backlog

See [the decision backlog](architecture-decisions.md). Twelve decisions unblock
most of the register; the first three are prerequisites for the rest.

## What is deliberately deferred

The PRD already defers, and this audit does not count them as forgotten:

- quoting, scheduling, payment, payroll, and accounting systems;
- platform services: accounts, roles, billing, dashboards, and fleet data
  stores ("No platform architecture is defined; this is P2");
- firmware, board packaging, applications for people, and transfer engineering;
- high-rise, interior, roof, and conservatory work;
- fully unattended operation;
- heavy wind, freezing, storms, unsafe ground, and poor access.

The gap is not that they are deferred. It is that **the seams they need are not
defined**, so the deferral cannot be honoured without redesigning the parts that
ship first. The register marks each of these as "deferred, no seam" rather than
"forgotten".
