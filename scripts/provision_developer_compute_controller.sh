#!/usr/bin/env bash

set -euo pipefail

readonly SERVICE_USER=developer-compute
readonly SERVICE_ROOT=/var/lib/developer-compute-controller
readonly CREDENTIAL_ROOT=/etc/credstore.encrypted
readonly DEPLOY_ROOT=/opt/robot-cleaner/deploy/developer-compute

fail() {
    echo "error: $*" >&2
    exit 1
}

usage() {
    cat <<'EOF'
Usage:
  sudo scripts/provision_developer_compute_controller.sh --install-service
  gh auth token | ssh OVH sudo /opt/robot-cleaner/scripts/provision_developer_compute_controller.sh --credential github
  ssh OVH sudo /opt/robot-cleaner/scripts/provision_developer_compute_controller.sh --credential hetzner < hetzner-token
  ssh OVH sudo /opt/robot-cleaner/scripts/provision_developer_compute_controller.sh --credential ssh < ~/.ssh/robot-compute

Credential values are read only from standard input and encrypted immediately
with the OVH host key. They are never accepted as arguments or environment values.
EOF
}

[[ $EUID -eq 0 ]] || fail "run this script as root"
[[ $# -ge 1 ]] || { usage; exit 1; }

case "$1" in
    --install-service)
        [[ $# -eq 1 ]] || fail "--install-service takes no additional arguments"
        [[ -f ${DEPLOY_ROOT}/developer-compute-controller.service ]] || \
            fail "repository must be installed at /opt/robot-cleaner"
        if ! id "$SERVICE_USER" >/dev/null 2>&1; then
            useradd --system --home-dir "$SERVICE_ROOT" --create-home \
                --shell /usr/sbin/nologin "$SERVICE_USER"
        fi
        install -d -o "$SERVICE_USER" -g "$SERVICE_USER" -m 0700 "$SERVICE_ROOT"
        install -d -m 0700 "$CREDENTIAL_ROOT"
        install -d -m 0750 /etc/developer-compute
        if [[ ! -e /etc/developer-compute/controller.conf ]]; then
            install -m 0640 "${DEPLOY_ROOT}/controller.conf.example" \
                /etc/developer-compute/controller.conf
        fi
        install -m 0644 "${DEPLOY_ROOT}/developer-compute-controller.service" \
            /etc/systemd/system/developer-compute-controller.service
        systemctl daemon-reload
        systemctl enable developer-compute-controller.service
        ;;
    --credential)
        [[ $# -eq 2 ]] || fail "--credential requires github, hetzner, or ssh"
        case "$2" in
            github)
                credential_name=github-token
                destination=${CREDENTIAL_ROOT}/developer-compute-github-token.cred
                ;;
            hetzner)
                credential_name=hetzner-token
                destination=${CREDENTIAL_ROOT}/developer-compute-hetzner-token.cred
                ;;
            ssh)
                credential_name=ovh-ssh-key
                destination=${CREDENTIAL_ROOT}/developer-compute-ovh-ssh-key.cred
                ;;
            *) fail "--credential requires github, hetzner, or ssh" ;;
        esac
        umask 0077
        temporary=$(mktemp)
        trap 'shred -u "$temporary" 2>/dev/null || rm -f "$temporary"' EXIT
        IFS= read -r secret_value || true
        [[ -n $secret_value ]] || fail "credential is required on stdin"
        printf '%s' "$secret_value" >"$temporary"
        secret_value=
        systemd-creds encrypt --name="$credential_name" "$temporary" "${destination}.new"
        chmod 0600 "${destination}.new"
        mv "${destination}.new" "$destination"
        systemd-creds decrypt "$destination" - >/dev/null
        systemctl try-restart developer-compute-controller.service || true
        ;;
    --help)
        usage
        ;;
    *)
        fail "unknown operation: $1"
        ;;
esac
