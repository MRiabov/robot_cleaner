#!/usr/bin/env bash

set -euo pipefail

readonly DEFAULT_RUNNER_COUNT=2
readonly DEFAULT_RUNNER_LABEL=robot-ci
readonly RUNNER_USER=github-runner
readonly RUNNER_HOME=/home/github-runner
readonly RUNNER_ROOT=/opt/github-actions

usage() {
    cat <<'EOF'
Usage:
  sudo scripts/provision_github_actions_host.sh \
    --repository-url https://github.com/OWNER/REPOSITORY \
    --runner-version VERSION \
    --runner-sha256 SHA256 [options]

The script reads one GitHub Actions repository registration token from standard
input. Registration tokens are short-lived secrets and must not be passed as a
command-line argument or stored in the repository.

Options:
  --runner-count COUNT    Number of runner services (default: 2)
  --runner-label LABEL    Custom routing label (default: robot-ci)
  --help                  Show this help
EOF
}

fail() {
    echo "error: $*" >&2
    exit 1
}

repository_url=
runner_version=
runner_sha256=
runner_count=$DEFAULT_RUNNER_COUNT
runner_label=$DEFAULT_RUNNER_LABEL

while (($# > 0)); do
    case "$1" in
        --repository-url)
            repository_url=${2:-}
            shift 2
            ;;
        --runner-version)
            runner_version=${2:-}
            shift 2
            ;;
        --runner-sha256)
            runner_sha256=${2:-}
            shift 2
            ;;
        --runner-count)
            runner_count=${2:-}
            shift 2
            ;;
        --runner-label)
            runner_label=${2:-}
            shift 2
            ;;
        --help)
            usage
            exit 0
            ;;
        *)
            fail "unknown argument: $1"
            ;;
    esac
done

[[ $EUID -eq 0 ]] || fail "run this script as root"
[[ $repository_url =~ ^https://github\.com/[^/]+/[^/]+$ ]] || \
    fail "--repository-url must identify one GitHub repository"
[[ $runner_version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || \
    fail "--runner-version must contain a semantic version"
[[ $runner_sha256 =~ ^[0-9a-f]{64}$ ]] || \
    fail "--runner-sha256 must contain 64 lowercase hexadecimal characters"
[[ $runner_count =~ ^[1-9][0-9]*$ ]] || \
    fail "--runner-count must be a positive integer"
[[ $runner_label =~ ^[a-z0-9][a-z0-9._-]*$ ]] || \
    fail "--runner-label contains unsupported characters"
[[ $(uname -m) == x86_64 ]] || fail "this runner host requires x86_64"

IFS= read -r registration_token || true
[[ -n $registration_token ]] || fail "a registration token is required on stdin"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get upgrade --yes
apt-get install --yes --no-install-recommends \
    ca-certificates \
    curl \
    git \
    jq \
    libegl1 \
    libgl1 \
    libxrender1 \
    unattended-upgrades

if ! id "$RUNNER_USER" >/dev/null 2>&1; then
    useradd \
        --create-home \
        --home-dir "$RUNNER_HOME" \
        --shell /bin/bash \
        --user-group \
        "$RUNNER_USER"
fi

install -d -o "$RUNNER_USER" -g "$RUNNER_USER" -m 0750 "$RUNNER_ROOT"

if ! swapon --show=NAME --noheadings | grep -Fxq /swapfile; then
    if [[ ! -e /swapfile ]]; then
        fallocate -l 4G /swapfile
        chmod 0600 /swapfile
        mkswap /swapfile
    fi
    swapon /swapfile
fi
if ! grep -Eq '^/swapfile[[:space:]]' /etc/fstab; then
    echo '/swapfile none swap sw 0 0' >>/etc/fstab
fi

install -d -m 0755 /etc/ssh/sshd_config.d
install -d -m 0755 /run/sshd
cat >/etc/ssh/sshd_config.d/00-robot-ci-hardening.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
sshd -t
effective_sshd_config=$(sshd -T)
grep -Fxq 'passwordauthentication no' <<<"$effective_sshd_config"
grep -Fxq 'kbdinteractiveauthentication no' <<<"$effective_sshd_config"
grep -Fxq 'permitrootlogin no' <<<"$effective_sshd_config"
systemctl reload ssh

runner_archive="actions-runner-linux-x64-${runner_version}.tar.gz"
runner_url="https://github.com/actions/runner/releases/download/v${runner_version}/${runner_archive}"
temporary_archive=$(mktemp)
trap 'rm -f "$temporary_archive"' EXIT
curl --fail --location --retry 3 --output "$temporary_archive" "$runner_url"
echo "${runner_sha256}  ${temporary_archive}" | sha256sum --check --status || \
    fail "downloaded runner archive failed checksum verification"

for runner_number in $(seq 1 "$runner_count"); do
    runner_name="${runner_label}-${runner_number}"
    runner_labels="${runner_label},${runner_label}-ordinary"
    if [[ $runner_count -eq 1 ]]; then
        # A single-runner host must satisfy both scheduling roles.
        runner_labels="${runner_label},${runner_label}-ordinary,${runner_label}-genesis"
    elif [[ $runner_number -eq $runner_count ]]; then
        # Reserve exactly one runner on the host for Genesis-capable jobs while
        # retaining its base label so it can accept ordinary work when idle.
        runner_labels="${runner_label},${runner_label}-genesis"
    fi
    runner_directory="${RUNNER_ROOT}/${runner_name}"
    if [[ -e ${runner_directory}/.runner ]]; then
        fail "runner is already configured: ${runner_directory}"
    fi

    install -d -o "$RUNNER_USER" -g "$RUNNER_USER" -m 0750 "$runner_directory"
    tar -xzf "$temporary_archive" -C "$runner_directory"
    chown -R "$RUNNER_USER:$RUNNER_USER" "$runner_directory"

    (
        cd "$runner_directory"
        ./bin/installdependencies.sh
    )
    sudo -u "$RUNNER_USER" \
        HOME="$RUNNER_HOME" \
        "$runner_directory/config.sh" \
        --unattended \
        --replace \
        --url "$repository_url" \
        --token "$registration_token" \
        --name "$runner_name" \
        --labels "$runner_labels" \
        --work _work

    (
        cd "$runner_directory"
        ./svc.sh install "$RUNNER_USER"
        service_name=$(<.service)
        override_directory="/etc/systemd/system/${service_name}.d"
        install -d -m 0755 "$override_directory"
        cat >"${override_directory}/resources.conf" <<'EOF'
[Service]
TasksMax=512
Environment=PYTEST_XDIST_AUTO_NUM_WORKERS=2
EOF
        systemctl daemon-reload
        ./svc.sh start
    )
done

registration_token=
systemctl --no-pager --full list-units 'actions.runner.*'
