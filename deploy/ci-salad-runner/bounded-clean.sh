#!/usr/bin/env bash
set -euo pipefail
if ! timeout --signal=KILL 55 /opt/runner-hooks/clean; then
  touch /opt/actions-runner/.salad-state/unhealthy
  exit 1
fi
rm -f /opt/actions-runner/.salad-state/busy
