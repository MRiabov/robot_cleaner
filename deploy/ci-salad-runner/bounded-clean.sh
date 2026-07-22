#!/usr/bin/env bash
set -euo pipefail
if ! timeout --signal=KILL 55 /opt/runner-hooks/clean; then
  touch /run/salad-runner/unhealthy
  exit 1
fi
rm -f /run/salad-runner/busy
