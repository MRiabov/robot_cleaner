# General architecture todo

The owner actions owned here. Part of [the todo index](../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| Banned names in stored fields | Rename the stored field names that carry a banned bare term: `environment_configuration_digest`, `observation_reference`, `command_reference`, `decision_kind`, `stage_inventory_digest`. | The code scan in the docs check |
| Decision review | Walk every `ADR.md` document by document with the owner: answer the `## Open questions` and move each answer to `## Resolved questions`, split an entry that holds more than one decision, move a decision to the feature that acts on it, and rewrite the entry where it states a practice the owner does not accept. The entries written in the content move have never been reviewed in this form. | The next delivery batch; any implementation that cites an unsettled decision |
| The held-back refactor document | Delete `plans/oct-29/python-package-hierarchy-refactor.md` once the module inventory it carries has been used to write the move map. | The package restructure |
| The test path check | Extend `scripts/development/check_package_layout.py` so the path below a test's tier must name an existing owner path: `tests/general/policy/reference/test_oracle.py` requires `src/robot_cleaner/policy/reference/` to exist, and `tests/<tier>/tooling/` requires `scripts/development/`. The check lands with a `leftover_*.py` list that may only shrink, because today's flat tree does not satisfy it. | Any move that relocates a test |
