#!/usr/bin/env bash

set -euo pipefail

readonly RUNNER_USER=github-runner
readonly RUNNER_ROOT=/opt/actions-runner
readonly DEPLOY_ROOT=/opt/robot-cleaner/deploy/developer-compute

fail() {
    echo "error: $*" >&2
    exit 1
}

runner_version=
runner_sha256=
while (($# > 0)); do
    case "$1" in
        --runner-version) runner_version=${2:-}; shift 2 ;;
        --runner-sha256) runner_sha256=${2:-}; shift 2 ;;
        *) fail "unknown argument: $1" ;;
    esac
done

[[ $EUID -eq 0 ]] || fail "run this script as root"
[[ $(uname -m) == x86_64 ]] || fail "worker image must be x86_64"
[[ $runner_version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || fail "invalid runner version"
[[ $runner_sha256 =~ ^[0-9a-f]{64}$ ]] || fail "invalid runner checksum"
[[ -f ${DEPLOY_ROOT}/worker-control ]] || fail "repository must be installed at /opt/robot-cleaner"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install --yes --no-install-recommends \
    ca-certificates curl git libegl1 libgl1 libxrender1 sudo

if ! id "$RUNNER_USER" >/dev/null 2>&1; then
    useradd --create-home --home-dir /home/github-runner --shell /bin/bash \
        --user-group "$RUNNER_USER"
fi
install -d -o "$RUNNER_USER" -g "$RUNNER_USER" -m 0750 "$RUNNER_ROOT"
archive=$(mktemp)
trap 'rm -f "$archive"' EXIT
url="https://github.com/actions/runner/releases/download/v${runner_version}/actions-runner-linux-x64-${runner_version}.tar.gz"
curl --fail --location --retry 3 --output "$archive" "$url"
echo "${runner_sha256}  ${archive}" | sha256sum --check --status || \
    fail "runner checksum validation failed"
tar -xzf "$archive" -C "$RUNNER_ROOT"
chown -R "$RUNNER_USER:$RUNNER_USER" "$RUNNER_ROOT"
(
    cd "$RUNNER_ROOT"
    ./bin/installdependencies.sh
)

install -d -m 0755 /usr/local/lib/robot-compute
install -m 0755 "${DEPLOY_ROOT}/worker-control" \
    /usr/local/lib/robot-compute/worker-control
install -m 0755 "${DEPLOY_ROOT}/run-ephemeral" \
    /usr/local/lib/robot-compute/run-ephemeral
install -m 0644 "${DEPLOY_ROOT}/robot-compute-worker.service" \
    /etc/systemd/system/robot-compute-worker.service
systemctl daemon-reload
systemctl enable robot-compute-worker.service

# The snapshot contains no registration, repository credential, worktree, or
# job cache. Hetzner firewalls restrict SSH to the OVH controller address.
find "${RUNNER_ROOT}/_work" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} + 2>/dev/null || true
rm -f "${RUNNER_ROOT}/.credentials" "${RUNNER_ROOT}/.credentials_rsaparams" \
    "${RUNNER_ROOT}/.runner"
