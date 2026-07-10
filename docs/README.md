# Documentation

Documentation is organized by architectural ownership:

- [Product requirements](./product/prd.md): product behavior, users, constraints, stories, and acceptance criteria independent of implementation.
- [Hardware architecture](./hardware/architecture.md): mechanical, electrical, water, sensing, power, and physical-stability design.
- [Robot runtime](./software/robot-runtime/architecture.md): firmware boundary, on-robot execution, state, commands, local control, and safety integration.
- [AI/ML architecture](./software/ai-ml/architecture.md): learned perception, action proposal, reconstruction, reasoning, data, and evaluation.
- [Platform architecture](./software/platform/architecture.md): remote supervision, job/fleet data, cloud synchronization, access control, and updates.
- [Simulation architecture](./software/simulation/architecture.md): Genesis, robot dynamics models, scenarios, latency verification, and HIL.
- [Software quality standards](./software/quality-standards.md): repository-wide implementation and verification standards.
- [Images](./images/): images referenced by documentation.

Place a decision in the narrowest document that owns it. Link across boundaries instead of maintaining duplicate definitions.
