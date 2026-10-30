# Command authorization decisions

Numbered decisions owned by the command-authorization feature. The entry format
is in [the docs conventions](../../../docs-conventions.md#decisions).

### 01. Control authority is a source label with precedence, not authentication

**Decided:** local, remote, and autonomy are labels on the actuator command, and
the runtime accepts an actuator command only from the active label. Local always
wins: a local request stops persistent actuation, takes the source, and needs no
approval from anyone else. Remote can be selected only after the local control
panel enables it, and disabling it restores local control. Selecting another
source stops persistent actuation before the new source can act. Accounts,
credentials, and sessions are P2.

**Why:** the field technician stands next to the robot and the property, and a
remote session that could outrank them would move the machine with nobody near
it able to stop it.

**Rejected:** an authenticated remote session as the P0 authority mechanism,
which would have made the safety path depend on a platform account component
that does not exist yet.

2026-06-29

## Open questions

- [01](#01-control-authority-is-a-source-label-with-precedence-not-authentication)
  is a P0 safety decision with a P2 security answer. Before a remote supervisor
  can act, what proves the label, and does that mechanism have to be decided
  here?
