#!/usr/bin/env bash

set -euo pipefail

readonly SERVICE_USER=developer-compute
readonly SERVICE_ROOT=/var/lib/developer-compute-salad
readonly CREDENTIAL_ROOT=/etc/credstore.encrypted
readonly CONFIG_ROOT=/etc/developer-compute
readonly DEPLOY_ROOT=/opt/robot-cleaner/deploy/developer-compute-salad

fail() {
    echo "error: $*" >&2
    exit 1
}

usage() {
    cat <<'EOF'
Usage:
  sudo scripts/provision_developer_compute_salad.sh --install-service
  ssh OVH sudo /opt/robot-cleaner/scripts/provision_developer_compute_salad.sh --credential salad-api < salad-api-key
  ssh OVH sudo /opt/robot-cleaner/scripts/provision_developer_compute_salad.sh --credential ghcr < ghcr-read-token

Both credentials are read only from standard input and encrypted immediately
with the OVH host key. The GHCR token must be read-only for the worker package.
It is sent to Salad only while creating the private-image container group and
is never placed in a worker environment.
EOF
}

[[ $EUID -eq 0 ]] || fail "run this script as root"
[[ $# -ge 1 ]] || { usage; exit 1; }

install_credential() {
    local credential_name=$1
    local destination=$2
    local temporary
    umask 0077
    temporary=$(mktemp)
    trap 'shred -u "$temporary" 2>/dev/null || rm -f "$temporary"' EXIT
    dd of="$temporary" status=none
    [[ -s $temporary ]] || fail "credential is required on stdin"
    systemd-creds encrypt --name="$credential_name" "$temporary" "${destination}.new"
    chmod 0600 "${destination}.new"
    mv "${destination}.new" "$destination"
    systemd-creds decrypt "$destination" - >/dev/null
}

case "$1" in
    --install-service)
        [[ $# -eq 1 ]] || fail "--install-service takes no additional arguments"
        [[ -f ${DEPLOY_ROOT}/developer-compute-salad-reconcile.service ]] || \
            fail "repository must be installed at /opt/robot-cleaner"
        if ! id "$SERVICE_USER" >/dev/null 2>&1; then
            useradd --system --home-dir "$SERVICE_ROOT" --create-home \
                --shell /usr/sbin/nologin "$SERVICE_USER"
        fi
        install -d -o "$SERVICE_USER" -g "$SERVICE_USER" -m 0700 "$SERVICE_ROOT"
        install -d -m 0700 "$CREDENTIAL_ROOT"
        install -d -m 0750 "$CONFIG_ROOT"
        if [[ ! -e ${CONFIG_ROOT}/salad.conf ]]; then
            install -m 0640 "${DEPLOY_ROOT}/salad.conf.example" \
                "${CONFIG_ROOT}/salad.conf"
        fi
        install -m 0644 "${DEPLOY_ROOT}/developer-compute-salad-reconcile.service" \
            /etc/systemd/system/developer-compute-salad-reconcile.service
        install -m 0644 "${DEPLOY_ROOT}/developer-compute-salad-reconcile.timer" \
            /etc/systemd/system/developer-compute-salad-reconcile.timer
        systemctl daemon-reload
        systemctl enable --now developer-compute-salad-reconcile.timer
        ;;
    --credential)
        [[ $# -eq 2 ]] || fail "--credential requires salad-api or ghcr"
        case "$2" in
            salad-api)
                install_credential salad-api-key \
                    "${CREDENTIAL_ROOT}/developer-compute-salad-api-key.cred"
                ;;
            ghcr)
                install_credential ghcr-token \
                    "${CREDENTIAL_ROOT}/developer-compute-salad-ghcr-token.cred"
                ;;
            *) fail "--credential requires salad-api or ghcr" ;;
        esac
        systemctl try-restart developer-compute-salad-reconcile.service || true
        ;;
    --help)
        usage
        ;;
    *)
        fail "unknown operation: $1"
        ;;
esac
